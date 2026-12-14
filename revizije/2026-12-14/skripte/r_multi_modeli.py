# -*- coding: utf-8 -*-
"""Višefaktorski laboratorij, korak 2: modeli naspram cijene, hodom naprijed (14.12.2026 11:02).

Pragovi zapisani PRIJE podataka: revizije/2026-12-14/PRAGOVI_VISEFAKTORSKI_2026-12-14.md (10:55).
Ulaz: .cache/lab_2026-12-14/multi_znacajke.pkl (korak 1, r_multi_znacajke.py).

Modeli (sve u numpyju, bez vanjskih paketa):
  B0  čista devigirana cijena;
  B1  kalibrirana cijena (samo nagib na logit cijene) — pošteno mjerilo;
  M1  L2 logistička regresija s pomakom logit(cijena) + sve varijable (+ cijena × kontekst);
  M2  gradient boosting (Newtonova stabla, dubina 2 ili 3), polazi od cijene, uči samo odstupanje;
  M3  samo varijable, BEZ cijene — opis, ne test.
Testovi: uči ≤ 2023 → 2024; ≤ 2024 → 2025; ≤ 2025 → 2026. Postavke se biraju samo na unutarnjem
vremenskom rezu učenja (zadnjih 25%). Interval: bootstrap po turnirima (2.000).
    python revizije/2026-12-14/skripte/r_multi_modeli.py
"""
import math
import os
import sys
import time

import numpy as np
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
LAB = os.path.join(ROOT, ".cache", "lab_2026-12-14")
rng = np.random.default_rng(1412)
t0 = time.time()


from r_multi_lib import GBM, fit_logit, ll_vec, logit, sig  # noqa: E402


# ── Podaci i varijable ───────────────────────────────────────────────────────────────────────────
df = pd.read_pickle(os.path.join(LAB, "multi_znacajke.pkl")).sort_values("date").reset_index(drop=True)
# ISTRAŽIVANJE (dodano 14.12.2026 11:05, NAKON glavnog testa; ne može dati "PROLAZI"):
#   --cijena avg  mjerilo = devig prosjeka kladionica (mekše, bliže SuperSportu) umjesto Pinnaclea;
#   --siri-lam    mreža kazne do 1e6 (u glavnom testu M1 je u sva 3 testa izabrao rub mreže 10.000);
#   --prag X      prag oklade (glavni test: 0,03).
ARGS = sys.argv[1:]
# ISTRAŽIVANJE (14.12.2026 14:40, prijedlog skeptika, NAKON glavnog testa):
#   --samo-ps     samo mečevi s Pinnacle kvotom (makne ~20% mečeva gdje je mjerilo prosjek kladionica).
if "--samo-ps" in ARGS:
    _pa, _pb = df.A_odds_ps.astype(float), df.B_odds_ps.astype(float)
    df = df[(_pa > 1) & (_pb > 1)].reset_index(drop=True)
    print(f"SAMO MEČEVI S PINNACLE KVOTOM (istraživanje): {len(df)}")
if "--cijena" in ARGS and ARGS[ARGS.index("--cijena") + 1] == "avg":
    _oa, _ob = df.A_odds_avg.astype(float), df.B_odds_avg.astype(float)
    _ok = (_oa > 1) & (_ob > 1)                     # 2 retka bez ispravne prosječne kvote -> ostaje Pinnacle
    _a, _b = 1 / _oa, 1 / _ob
    df["pA"] = np.where(_ok, _a / (_a + _b), df.pA.astype(float))
    print("MJERILO: devigirani PROSJEK kladionica (istraživanje)")
PRAG = float(ARGS[ARGS.index("--prag") + 1]) if "--prag" in ARGS else 0.03
# --godine 2023   testne godine (zadano 2024,2025,2026). Dodano 14.12.2026 14:45 za provjeru K28 na 2023.
#                 (prag zapisan prije pokretanja: PRAGOVI_VISEFAKTORSKI_2026-12-14.md, dodatak 14:45).
TEST_YEARS = (tuple(int(x) for x in ARGS[ARGS.index("--godine") + 1].split(","))
              if "--godine" in ARGS else (2024, 2025, 2026))
df["lp"] = logit(df.pA.to_numpy(dtype=float))
SIDE = ["rest", "last_min", "last_dec", "lay21", "m7", "m14", "min7", "spw", "rpw", "ace", "dfr", "fin", "bps",
        "sv_n", "tb", "tb_n", "dec", "act52", "form10", "fres10", "fres20", "oelo10", "sw", "gssf", "thist",
        "tplayed", "elo", "elo_s", "n_elo", "rank", "pts", "q", "ll", "wc", "age", "ht", "lefty", "home"]
for c in SIDE:                                      # prazno -> prosjek stupca (obje strane zajedno)
    m = pd.concat([df["A_" + c], df["B_" + c]]).astype(float).mean()
    df["A_" + c] = df["A_" + c].astype(float).fillna(m)
    df["B_" + c] = df["B_" + c].astype(float).fillna(m)
df["pace_a"] = df.pace_a.astype(float).fillna(0.0)
df["pace_p"] = df.pace_p.astype(float).fillna(0.0)
ser = df.series.astype(str)
CTX = {"clay": (df.surface == "Clay"), "grass": (df.surface == "Grass"), "indoor": df.indoor == 1,
       "gs": ser == "Grand Slam", "m1000": ser == "Masters 1000", "a500": ser == "ATP500",
       "finals": ser == "Masters Cup", "bo5": df.bo5 == 1, "late": df.rord >= 5}
CTX = {k: v.astype(float).to_numpy() for k, v in CTX.items()}


def diffs(d: pd.DataFrame, sw: bool = False) -> dict:
    """Antisimetrične varijable A − B (sw=True: zamijenjene strane)."""
    a, b = ("B_", "A_") if sw else ("A_", "B_")
    s = -1.0 if sw else 1.0
    X = {}
    for c in ["spw", "rpw", "ace", "dfr", "fin", "bps", "tb", "dec", "form10", "fres10", "fres20", "rest",
              "m7", "m14", "min7", "last_min", "last_dec", "lay21", "q", "ll", "wc", "thist", "tplayed", "sw",
              "gssf", "age", "ht", "lefty", "home"]:
        X["d_" + c] = d[a + c].to_numpy() - d[b + c].to_numpy()
    X["d_elo"] = (d[a + "elo"].to_numpy() - d[b + "elo"].to_numpy()) / 100.0
    X["d_elo_s"] = (d[a + "elo_s"].to_numpy() - d[b + "elo_s"].to_numpy()) / 100.0
    X["d_oelo10"] = (d[a + "oelo10"].to_numpy() - d[b + "oelo10"].to_numpy()) / 100.0
    X["d_lrank"] = np.log(d[b + "rank"].to_numpy()) - np.log(d[a + "rank"].to_numpy())
    X["d_lpts"] = np.log1p(d[a + "pts"].to_numpy()) - np.log1p(d[b + "pts"].to_numpy())
    X["d_lact"] = np.log1p(d[a + "act52"].to_numpy()) - np.log1p(d[b + "act52"].to_numpy())
    X["d_lnelo"] = np.log1p(d[a + "n_elo"].to_numpy()) - np.log1p(d[b + "n_elo"].to_numpy())
    X["d_sr"] = X["d_spw"] + X["d_rpw"]
    X["h2h"] = s * d.h2h.to_numpy(dtype=float)
    X["h2h_n_s"] = s * np.sign(d.h2h.to_numpy(dtype=float)) * np.log1p(d.h2h_n.to_numpy(dtype=float))
    X["co"] = s * d.co.to_numpy(dtype=float)
    X["pace_ace"] = d.pace_a.to_numpy() * X["d_ace"] * 100.0
    X["pace_spw"] = d.pace_p.to_numpy() * X["d_spw"] * 100.0
    return X


GROUPS = {
    "rejting (ELO, rang, bodovi)": ["d_elo", "d_elo_s", "d_lrank", "d_lpts", "d_lnelo"],
    "servis/povrat": ["d_spw", "d_rpw", "d_ace", "d_dfr", "d_fin", "d_bps", "d_sr"],
    "forma": ["d_form10", "d_fres10", "d_fres20", "d_oelo10", "d_lact"],
    "umor i odmor": ["d_rest", "d_m7", "d_m14", "d_min7", "d_last_min", "d_last_dec", "d_lay21"],
    "brzina terena": ["pace_ace", "pace_spw"],
    "LL/Q/WC": ["d_q", "d_ll", "d_wc"],
    "tie-break i odlučujući set": ["d_tb", "d_dec"],
    "turnir i sezona": ["d_thist", "d_tplayed", "d_sw", "d_gssf", "co"],
    "H2H": ["h2h", "h2h_n_s"],
    "ostalo (dob, visina, ljevak, domaći)": ["d_age", "d_ht", "d_lefty", "d_home"],
}
ALL = [c for g in GROUPS.values() for c in g]


def lin_matrix(d, cols, sw=False, with_price=True):
    X = diffs(d, sw)
    M = [X[c] for c in cols]
    if with_price:
        lp = -d.lp.to_numpy() if sw else d.lp.to_numpy()
        M.append(lp)                                   # rekalibracija nagiba
        idx = d.index.to_numpy()
        for k in ("clay", "grass", "indoor", "gs", "m1000", "a500", "finals", "bo5", "late"):
            M.append(lp * CTX[k][idx])                 # cijena × kontekst (kao prior Intuicije)
    return np.column_stack(M)


def both(d, cols, with_price=True):
    """Obje orijentacije za učenje (antisimetrija; y i cijena se okreću)."""
    X = np.vstack([lin_matrix(d, cols, False, with_price), lin_matrix(d, cols, True, with_price)])
    y = np.concatenate([d.y.to_numpy(), 1 - d.y.to_numpy()])
    off = np.concatenate([d.lp.to_numpy(), -d.lp.to_numpy()]) if with_price else np.zeros(len(y))
    return X, y, off


LAMS = (1.0, 3.0, 10.0, 30.0, 100.0, 300.0, 1000.0, 3000.0, 10000.0)
if "--siri-lam" in ARGS:
    LAMS = LAMS + (30000.0, 100000.0, 1000000.0)


def lin_model(tr, te, cols, with_price=True):
    """L2 logistička; jačina kazne na unutarnjem rezu (zadnjih 25% učenja po datumu)."""
    cut = tr.date.quantile(0.75)
    tin, val = tr[tr.date <= cut], tr[tr.date > cut]
    Xi, yi, oi = both(tin, cols, with_price)
    sd = Xi.std(axis=0)
    sd[sd == 0] = 1.0
    Xv = lin_matrix(val, cols, False, with_price) / sd
    ov = val.lp.to_numpy() if with_price else np.zeros(len(val))
    best = None
    for lam in LAMS:
        b = fit_logit(Xi / sd, oi, yi, lam)
        v = ll_vec(sig(ov + Xv @ b), val.y.to_numpy()).mean()
        if best is None or v < best[0]:
            best = (v, lam)
    X, y, off = both(tr, cols, with_price)
    sd = X.std(axis=0)
    sd[sd == 0] = 1.0
    b = fit_logit(X / sd, off, y, best[1])
    Xt = lin_matrix(te, cols, False, with_price) / sd
    ot = te.lp.to_numpy() if with_price else np.zeros(len(te))
    return sig(ot + Xt @ b), best[1], b


TREE_SIDE = ["rest", "m7", "min7", "last_dec", "q", "ll", "age"]
TREE_CTX = ["clay", "grass", "indoor", "gs", "m1000", "a500", "finals", "bo5"]


def tree_matrix(d, sw=False):
    X = diffs(d, sw)
    a, b = ("B_", "A_") if sw else ("A_", "B_")
    cols = [X[c] for c in ALL]
    names = list(ALL)
    for c in TREE_SIDE:
        cols += [d[a + c].to_numpy(), d[b + c].to_numpy()]
        names += ["A_" + c, "B_" + c]
    idx = d.index.to_numpy()
    for c in TREE_CTX:
        cols.append(CTX[c][idx])
        names.append(c)
    cols += [d.rord.to_numpy(dtype=float), d.pace_a.to_numpy(), d.pace_p.to_numpy(),
             (-d.lp.to_numpy() if sw else d.lp.to_numpy())]
    names += ["rord", "pace_a", "pace_p", "logit_cijena"]
    return np.column_stack(cols), names


def tree_both(d):
    X1, names = tree_matrix(d, False)
    X2, _ = tree_matrix(d, True)
    return (np.vstack([X1, X2]), np.concatenate([d.y.to_numpy(), 1 - d.y.to_numpy()]),
            np.concatenate([d.lp.to_numpy(), -d.lp.to_numpy()]), names)


def gbm_model(tr, te):
    cut = tr.date.quantile(0.75)
    tin, val = tr[tr.date <= cut], tr[tr.date > cut]
    Xi, yi, oi, names = tree_both(tin)
    Xv, _ = tree_matrix(val, False)
    best = None
    for depth in (2, 3):
        g = GBM(depth=depth).fit(Xi, yi, oi, Xv, val.y.to_numpy(), val.lp.to_numpy())
        if best is None or g.val_ll < best[0]:
            best = (g.val_ll, depth, g.best_rounds)
    X, y, off, names = tree_both(tr)
    rounds = max(best[2], 1)
    g = GBM(depth=best[1]).fit(X, y, off, fixed_rounds=rounds)
    Xa, _ = tree_matrix(te, False)
    Xs, _ = tree_matrix(te, True)
    m = te.lp.to_numpy() + 0.5 * (g.margin(Xa) - g.margin(Xs))    # simetrizirano
    return sig(m), best, g.importance(names)


# ── Hod naprijed ─────────────────────────────────────────────────────────────────────────────────
res = []
imps = []
lin_info = []
for test_year in TEST_YEARS:
    tr = df[df.year < test_year]
    te = df[df.year == test_year]
    y = te.y.to_numpy()
    pB0 = te.pA.to_numpy()
    # B1: samo nagib cijene
    Xb1 = np.concatenate([tr.lp.to_numpy(), -tr.lp.to_numpy()])[:, None]
    yb1 = np.concatenate([tr.y.to_numpy(), 1 - tr.y.to_numpy()])
    c = fit_logit(Xb1, Xb1[:, 0], yb1, 1e-6)[0]
    pB1 = sig(te.lp.to_numpy() * (1 + c))
    pM1, lam1, beta1 = lin_model(tr, te, ALL, True)
    pM3, lam3, _ = lin_model(tr, te, ALL, False)
    pM2, gbest, imp = gbm_model(tr, te)
    imps.append(imp.rename(test_year))
    lin_info.append((test_year, 1 + c, lam1, lam3, gbest))
    grp = {}
    for gname, cols in GROUPS.items():
        grp[gname] = lin_model(tr, te, cols, True)[0]
    out = pd.DataFrame({"year": test_year, "tid": te.tid.to_numpy(), "y": y, "pA": pB0, "B1": pB1, "M1": pM1,
                        "M2": pM2, "M3": pM3, "fair_src": te.fair_src.to_numpy(),
                        "oA_ps": te.A_odds_ps.to_numpy(dtype=float), "oB_ps": te.B_odds_ps.to_numpy(dtype=float),
                        "oA_avg": te.A_odds_avg.to_numpy(dtype=float), "oB_avg": te.B_odds_avg.to_numpy(dtype=float),
                        "oA_max": te.A_odds_max.to_numpy(dtype=float), "oB_max": te.B_odds_max.to_numpy(dtype=float)})
    for gname, p in grp.items():
        out["G:" + gname] = p
    res.append(out)
    print(f"test {test_year}: uči {len(tr)}, test {len(te)}; nagib cijene {1 + c:.3f}; M1 λ={lam1:g}; "
          f"M3 λ={lam3:g}; M2 dubina {gbest[1]}, stabala {gbest[2]} ({time.time() - t0:.0f} s)")

R = pd.concat(res, ignore_index=True)
R.to_pickle(os.path.join(LAB, "multi_predikcije" + ("_istr_samo_ps" if "--samo-ps" in ARGS else
                                                    "_istr_g" + "_".join(map(str, TEST_YEARS)) if "--godine" in ARGS else
                                                    "_istr" if ARGS else "") + ".pkl"))


def boot_mean(vals, groups, reps=2000, seed=11):
    """Bootstrap po turnirima: interval za prosjek po meču."""
    g = pd.Series(vals).groupby(np.asarray(groups))
    s, n = g.sum().to_numpy(), g.size().to_numpy()
    r = np.random.default_rng(seed)
    G = len(s)
    out = np.empty(reps)
    for b in range(reps):
        k = r.integers(0, G, G)
        out[b] = s[k].sum() / n[k].sum()
    return out


print("\n=== GLAVNI TEST: log-gubitak izvan uzorka (manje = bolje), dobitak naspram B1 ===")
for yr_ in (*TEST_YEARS, "sve"):
    S = R if yr_ == "sve" else R[R.year == yr_]
    yv = S.y.to_numpy()
    line = f"{str(yr_):5s} n={len(S):5d} | "
    for mname in ("pA", "B1", "M1", "M2", "M3"):
        line += f"{mname if mname != 'pA' else 'B0'} {ll_vec(S[mname].to_numpy(), yv).mean():.4f}  "
    print(line)
print("\nDobitak = log-gubitak(B1) − log-gubitak(model); + znači da model zna nešto što cijena nema.")
for mname in ("M1", "M2"):
    d = ll_vec(R.B1.to_numpy(), R.y.to_numpy()) - ll_vec(R[mname].to_numpy(), R.y.to_numpy())
    bs = boot_mean(d, R.tid.to_numpy())
    lo, hi = np.quantile(bs, [0.0125, 0.9875])
    per = [float((ll_vec(S.B1.to_numpy(), S.y.to_numpy()) - ll_vec(S[mname].to_numpy(), S.y.to_numpy())).mean())
           for _, S in R.groupby("year")]
    print(f"  {mname}: dobitak {d.mean():+.5f}  97,5% [{lo:+.5f}, {hi:+.5f}]  po godinama "
          + " / ".join(f"{x:+.5f}" for x in per))
d0 = ll_vec(R.pA.to_numpy(), R.y.to_numpy()) - ll_vec(R.B1.to_numpy(), R.y.to_numpy())
bs0 = boot_mean(d0, R.tid.to_numpy())
print(f"  (B1 naspram B0 — sama kalibracija cijene: {d0.mean():+.5f} [{np.quantile(bs0, 0.025):+.5f}, "
      f"{np.quantile(bs0, 0.975):+.5f}])")

print("\n=== OPIS: koliko varijable same znaju o pobjedniku (M3, bez cijene) ===")
for mname, lbl in (("pA", "cijena (B0)"), ("M3", "samo varijable (M3)"), ("M1", "cijena + varijable (M1)")):
    acc = float(((R[mname] > 0.5) == (R.y == 1)).mean())
    print(f"  {lbl:26s} log-gubitak {ll_vec(R[mname].to_numpy(), R.y.to_numpy()).mean():.4f}, "
          f"pogađa pobjednika {acc:.1%}")
print(f"  (novčić: log-gubitak {math.log(2):.4f}, pogađa 50%)")


def bets(S, mname, thr=None):
    thr = PRAG if thr is None else thr
    e = S[mname].to_numpy() - S.pA.to_numpy()
    side_a = e >= thr
    side_b = e <= -thr
    sel = side_a | side_b
    won = np.where(side_a, S.y, 1 - S.y)[sel]
    pf = np.where(side_a, S.pA, 1 - S.pA)[sel]
    o_ps = np.where(side_a, S.oA_ps, S.oB_ps)[sel]
    o_avg = np.where(side_a, S.oA_avg, S.oB_avg)[sel]
    o_max = np.where(side_a, S.oA_max, S.oB_max)[sel]
    return won, pf, o_ps, o_avg, o_max, S.tid.to_numpy()[sel], S.year.to_numpy()[sel]


print(f"\n=== OKLADE: model vidi ≥ {PRAG * 100:.0f}pp više od cijene (jedna strana po meču) ===")
for mname in ("B1", "M1", "M2"):
    won, pf, o_ps, o_avg, o_max, tids, yrs = bets(R, mname)
    if len(won) == 0:
        print(f"  {mname}: 0 oklada")
        continue
    ed = won - pf
    bs = boot_mean(ed, tids)
    lo, hi = np.quantile(bs, [0.025, 0.975])
    h1 = ed[yrs <= 2025].mean() * 100 if (yrs <= 2025).any() else float("nan")
    h2 = ed[yrs == 2026].mean() * 100 if (yrs == 2026).any() else float("nan")
    m_ps, m_avg = ~np.isnan(o_ps), ~np.isnan(o_avg)
    roi_ps = float((won[m_ps] * o_ps[m_ps] - 1).mean() * 100)
    roi_avg = float((won[m_avg] * o_avg[m_avg] - 1).mean() * 100)
    roi_max = float((won * np.nan_to_num(o_max) - 1)[~np.isnan(o_max)].mean() * 100)
    print(f"  {mname}: n={len(won)}, edge {ed.mean() * 100:+.2f}pp [{lo * 100:+.2f}, {hi * 100:+.2f}], "
          f"polovice {h1:+.2f} / {h2:+.2f}pp | ROI Pinnacle {roi_ps:+.2f}%, prosjek kladionica {roi_avg:+.2f}%, "
          f"najbolja kvota {roi_max:+.2f}%")

print("\n=== ISTRAŽIVANJE (ne odlučuje): svaka skupina SAMA uz cijenu, dobitak naspram B1 ===")
for gname in GROUPS:
    d = ll_vec(R.B1.to_numpy(), R.y.to_numpy()) - ll_vec(R["G:" + gname].to_numpy(), R.y.to_numpy())
    bs = boot_mean(d, R.tid.to_numpy())
    lo, hi = np.quantile(bs, [0.025, 0.975])
    per = [float((ll_vec(S.B1.to_numpy(), S.y.to_numpy()) - ll_vec(S["G:" + gname].to_numpy(), S.y.to_numpy())).mean())
           for _, S in R.groupby("year")]
    print(f"  {gname:38s} {d.mean():+.5f} [{lo:+.5f}, {hi:+.5f}]  godine "
          + " / ".join(f"{x:+.5f}" for x in per))

print("\n=== ISTRAŽIVANJE: najvažnije varijable u M2 (udio dobitka podjela, prosjek 3 testa) ===")
I = pd.concat(imps, axis=1).fillna(0).mean(axis=1).sort_values(ascending=False)
for k_, v_ in I.head(15).items():
    print(f"  {k_:16s} {v_:.1%}")
print(f"\nGotovo ({time.time() - t0:.0f} s).")
