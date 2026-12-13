# -*- coding: utf-8 -*-
"""Zimska revizija 13.12.2026 — T6: brzina terena (profil turnira iz prethodne 3 godine) (13.12.2026 19:20).

Pragovi: PRAGOVI_REVIZIJA_2026-12-13.md (T6a, T6b; 13.12.2026 19:00, prije podataka).
Podaci: .cache/lab_2026-12-13 (TML 2000–2026 + tennis-data 2022–2026 s cijenom).
Indeks brzine turnira T u godini Y = prosjek "viška" osvojenih poena na servisu (i asova) na T u godinama
Y−3..Y−1, gdje je višak = stvarni udio − (sezonski prosjek servera + sezonski prosjek koliko returner
dopušta − prosjek toura). Bez curenja: indeks za Y koristi samo ranije godine; 12/24-mjesečne osobine
igrača samo mečeve PRIJE dana meča.
    python revizije/2026-12-13/skripte/r_lab_brzina.py
"""
import math
import os
from bisect import bisect_left

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
LAB = os.path.join(ROOT, ".cache", "lab_2026-12-13")
rng = np.random.default_rng(1312)

tml = pd.read_pickle(os.path.join(LAB, "tml.pkl"))
td = pd.read_pickle(os.path.join(LAB, "td_joined.pkl"))

M = tml[(tml.src == "main") & tml.tourney_level.isin(["G", "M", "A", "250", "500"])].copy()
M = M[M.w_svpt.notna() & M.l_svpt.notna() & (M.w_svpt > 20) & (M.l_svpt > 20)]
M["year"] = M.tourney_date.dt.year
M["code"] = M.tourney_id.astype(str).str.split("-").str[1]
M["surf"] = M.surface.astype(str)
M["io"] = M.indoor.fillna("O").astype(str)

# strana = server
rows = []
for r in M.itertuples(index=False):
    for s, o in (("w", "l"), ("l", "w")):
        svpt = getattr(r, f"{s}_svpt")
        fin = getattr(r, f"{s}_1stIn")
        rows.append((r.year, r.code, r.tourney_name, r.surf, r.io, r.approx_date,
                     getattr(r, "winner_id" if s == "w" else "loser_id"), getattr(r, "loser_id" if s == "w" else "winner_id"),
                     svpt, getattr(r, f"{s}_ace"), getattr(r, f"{s}_df"), fin, getattr(r, f"{s}_1stWon"),
                     getattr(r, f"{s}_2ndWon"), getattr(r, f"{s}_SvGms"), getattr(r, f"{s}_bpFaced"),
                     getattr(r, f"{s}_bpSaved"), r.minutes, r.score))
S = pd.DataFrame(rows, columns=["year", "code", "tname", "surf", "io", "date", "srv", "ret", "svpt", "ace", "df",
                                "fin", "w1", "w2", "sg", "bpf", "bps", "minutes", "score"])
S = S[S.sg > 0]
S["spw"] = (S.w1 + S.w2) / S.svpt
S["acer"] = S.ace / S.svpt
S["dfr"] = S.df / S.svpt
S["hold"] = (S.sg - (S.bpf - S.bps)) / S.sg

# prilagodba za igrače: sezonski prosjek servera i koliko returner dopušta (po podlozi-grupi: sve podloge zajedno)
def season_mean(col, key):
    g = S.groupby(["year", key])
    return (g[col].transform("sum") - S[col]) / (g[col].transform("count") - 1).replace(0, np.nan)   # bez ovog meča


S["tour_spw"] = S.groupby("year").spw.transform("mean")
S["tour_ace"] = S.groupby("year").acer.transform("mean")
S["srv_spw"] = season_mean("spw", "srv")
S["ret_spw"] = season_mean("spw", "ret")
S["srv_ace"] = season_mean("acer", "srv")
S["ret_ace"] = season_mean("acer", "ret")
S["x_spw"] = S.spw - (S.srv_spw + S.ret_spw - S.tour_spw)
S["x_ace"] = S.acer - (S.srv_ace + S.ret_ace - S.tour_ace)

# indeks po turniru-godini iz prethodne 3 godine
TY = S.groupby(["code", "year"]).agg(n=("x_spw", "count"), sx=("x_spw", "sum"), sa=("x_ace", "sum"),
                                       surf=("surf", "first"), io=("io", "first"), tname=("tname", "last"))
idx = {}
for (code, y), _ in TY.iterrows():
    pass
codes = TY.reset_index()
for code, g in codes.groupby("code"):
    g = g.set_index("year")
    for y in range(2019, 2027):
        prev = g.loc[[yy for yy in (y - 3, y - 2, y - 1) if yy in g.index]]
        if prev.n.sum() >= 60:          # 60 strana = 30 mečeva
            idx[(code, y)] = (prev.sx.sum() / prev.n.sum(), prev.sa.sum() / prev.n.sum(), int(prev.n.sum() // 2),
                              g.surf.iloc[-1], g.io.iloc[-1], g.tname.iloc[-1])
I = pd.DataFrame([(c, y, *v) for (c, y), v in idx.items()],
                 columns=["code", "year", "speed_spw", "speed_ace", "n3", "surf", "io", "tname"])
# tercile unutar podloge (sve godine zajedno)
I["terc"] = I.groupby("surf").speed_spw.transform(lambda s: pd.qcut(s, 3, labels=["spor", "srednji", "brz"]))

print("=== OPIS: indeks brzine (višak osvojenih poena na servisu, pp) — turniri 2026, po podlozi ===")
cur = I[I.year == 2026].sort_values(["surf", "speed_spw"])
for surf, g in cur.groupby("surf"):
    print(f"\n  {surf}: {len(g)} turnira")
    for r in g.itertuples(index=False):
        print(f"    {r.tname[:30]:30s} {'dvorana' if r.io == 'I' else 'otvoreno':8s} servis {100 * r.speed_spw:+5.1f}pp  asovi {100 * r.speed_ace:+5.2f}pp  ({r.terc}, {r.n3} meč.)")

# profil zadnje 3 godine (2023–2025) za turnire koji dolaze u siječnju i veljači
print("\n=== OPIS: sirovi profil 2023–2025 (prosjek po strani meča) ===")
prof = S[S.year.between(2023, 2025)].groupby("code").agg(
    turnir=("tname", "last"), podloga=("surf", "first"), mec=("spw", lambda s: len(s) // 2), asovi=("acer", "mean"),
    dvostruke=("dfr", "mean"), prvi_ulaz=("fin", "sum"), svpt=("svpt", "sum"), w1=("w1", "sum"), w2=("w2", "sum"),
    hold=("hold", "mean"), minute=("minutes", "mean"))
prof["prvi_%"] = prof.prvi_ulaz / prof.svpt
prof["1_won"] = prof.w1 / prof.prvi_ulaz
prof["2_won"] = prof.w2 / (prof.svpt - prof.prvi_ulaz)
tb = S[S.year.between(2023, 2025)].drop_duplicates(["code", "year", "date", "srv", "ret"])
want = ["Brisbane", "Hong Kong", "Adelaide", "Auckland", "Australian Open", "Montpellier", "Dallas", "Rotterdam",
        "Marseille", "Doha", "Dubai", "Delray", "Buenos Aires", "Rio", "Acapulco", "Indian Wells", "Miami"]
for r in prof.reset_index().itertuples(index=False):
    if any(w.lower() in str(r.turnir).lower() for w in want):
        print(f"  {r.turnir[:26]:26s} {r.podloga:5s} meč {r.mec:4d} | asovi {100 * r.asovi:4.1f}% dvostruke {100 * r.dvostruke:3.1f}% "
              f"1.ulaz {100 * getattr(r, '_12'):4.1f}% 1.osvojen {100 * getattr(r, '_13'):4.1f}% 2.osvojen {100 * getattr(r, '_14'):4.1f}% hold {100 * r.hold:4.1f}% minuta {r.minute:5.1f}")

# ---------------- T6a / T6b na mečevima s cijenom
td = td[td.tml_idx.notna()].copy()
td["tml_idx"] = td.tml_idx.astype(int)
T = tml.loc[td.tml_idx]
td["code"] = T.tourney_id.astype(str).str.split("-").str[1].values
td["year"] = td.Date.dt.year
td["wid"], td["lid"] = T.winner_id.values, T.loser_id.values
td["lvl"] = T.tourney_level.values
td = td[td.lvl.isin(["G", "M", "A", "250", "500"])]
td = td.merge(I[["code", "year", "speed_spw", "terc", "surf"]], on=["code", "year"], how="left")

# osobine igrača: 12 mj. SPW i 24 mj. TPW po terclu (mečevi glavnog ždrijeba + Challengeri sa statistikom)
H = tml[tml.src.isin(["main", "ch"]) & tml.w_svpt.notna() & tml.l_svpt.notna() & (tml.w_svpt > 20) & (tml.l_svpt > 20)].copy()
H["code"] = H.tourney_id.astype(str).str.split("-").str[1]
H["year"] = H.tourney_date.dt.year
H = H.merge(I[["code", "year", "terc"]], on=["code", "year"], how="left")
hist = {}
for r in H.itertuples(index=False):
    for me, op in (("w", "l"), ("l", "w")):
        pid = r.winner_id if me == "w" else r.loser_id
        sp = getattr(r, f"{me}_svpt")
        sw = getattr(r, f"{me}_1stWon") + getattr(r, f"{me}_2ndWon")
        rp = getattr(r, f"{op}_svpt")
        rw = rp - (getattr(r, f"{op}_1stWon") + getattr(r, f"{op}_2ndWon"))
        hist.setdefault(pid, []).append((r.approx_date, sp, sw, rp, rw, r.terc if isinstance(r.terc, str) else None, (r.code, r.year), str(r.surface)))
for pid in hist:
    hist[pid].sort(key=lambda x: x[0])
hdates = {pid: [x[0] for x in v] for pid, v in hist.items()}


def spw12(pid, D, ty):
    """ZAŠTITA OD CURENJA (13.12.2026, nakon prvog pokretanja): izbacuje se CIJELI isti turnir (ty =
    (kod, godina)) i sve od 3 dana prije meča, jer TML za starije godine ima samo procijenjeni datum
    meča pa bi sam testirani meč (ili kasnije runde) mogao ući u "povijest"."""
    v = hist.get(pid)
    if not v:
        return np.nan, 0
    lo = bisect_left(hdates[pid], D - pd.Timedelta(days=365))
    hi = bisect_left(hdates[pid], D - pd.Timedelta(days=3))
    seg = [x for x in v[lo:hi] if x[6] != ty]
    sp = sum(x[1] for x in seg)
    return ((sum(x[2] for x in seg) / sp) if sp > 200 else np.nan), len(seg)


def fit24(pid, D, terc, ty):
    v = hist.get(pid)
    if not v or not isinstance(terc, str):
        return np.nan
    lo = bisect_left(hdates[pid], D - pd.Timedelta(days=730))
    hi = bisect_left(hdates[pid], D - pd.Timedelta(days=3))
    seg = [x for x in v[lo:hi] if x[6] != ty]
    same = [x for x in seg if x[5] == terc]
    oth = [x for x in seg if x[5] is not None and x[5] != terc]
    if len(same) < 8 or len(oth) < 8:
        return np.nan
    t = lambda seg: (sum(x[2] + x[4] for x in seg) / sum(x[1] + x[3] for x in seg))
    return t(same) - t(oth)


def fit24s(pid, D, terc, ty, surf):
    """PROVJERA KRITIČARA (13.12.2026): isto kao fit24, ali "ista brzina" i "ostalo" samo unutar ISTE
    podloge kao testirani meč — da "ista tercila" ne znači "ista podloga" (forma na podlozi)."""
    v = hist.get(pid)
    if not v or not isinstance(terc, str):
        return np.nan
    lo = bisect_left(hdates[pid], D - pd.Timedelta(days=730))
    hi = bisect_left(hdates[pid], D - pd.Timedelta(days=3))
    seg = [x for x in v[lo:hi] if x[6] != ty and x[7] == surf]
    same = [x for x in seg if x[5] == terc]
    oth = [x for x in seg if x[5] is not None and x[5] != terc]
    if len(same) < 8 or len(oth) < 8:
        return np.nan
    t = lambda seg: (sum(x[2] + x[4] for x in seg) / sum(x[1] + x[3] for x in seg))
    return t(same) - t(oth)


A = []
for r in td.itertuples(index=False):
    if not isinstance(r.terc, str):
        continue
    ty = (r.code, r.year)
    sw, nw = spw12(r.wid, r.Date, ty)
    sl, nl = spw12(r.lid, r.Date, ty)
    fw, fl = fit24(r.wid, r.Date, r.terc, ty), fit24(r.lid, r.Date, r.terc, ty)
    fws, fls = fit24s(r.wid, r.Date, r.terc, ty, r.surf), fit24s(r.lid, r.Date, r.terc, ty, r.surf)
    A.append((r.Date, r.code, r.terc, r.surf, r.p_fair, sw, sl, fw, fl, fws, fls))
A = pd.DataFrame(A, columns=["date", "code", "terc", "surf", "p_w", "spw_w", "spw_l", "fit_w", "fit_l", "fit_ws", "fit_ls"])
med = A.date.median()


def side_table(mask_w, mask_l, A):
    """Strana koju bira pravilo: pobjednik ako mask_w, poraženi ako mask_l -> (win, p, date, code)."""
    a = A[mask_w].assign(win=1.0, p=lambda x: x.p_w)
    b = A[mask_l].assign(win=0.0, p=lambda x: 1 - x.p_w)
    out = pd.concat([a, b])
    out["res"] = out.win - out.p
    return out


def ci_diff(fast, slow, n=2000):
    codes = sorted(set(fast.code) | set(slow.code))
    fg, sg = dict(tuple(fast.groupby("code"))), dict(tuple(slow.groupby("code")))
    bs = []
    for _ in range(n):
        pick = rng.choice(codes, len(codes), replace=True)
        f = [fg[c] for c in pick if c in fg]
        s = [sg[c] for c in pick if c in sg]
        if f and s:
            bs.append(pd.concat(f).res.mean() - pd.concat(s).res.mean())
    return 100 * np.percentile(bs, 2.5), 100 * np.percentile(bs, 97.5)


print("\n=== T6a: BOLJI SERVER (12 mj., razlika ≥ 2pp) na brzom naspram sporog turnira ===")
good = A.spw_w.notna() & A.spw_l.notna()
bs_side = side_table(good & (A.spw_w - A.spw_l >= 0.02), good & (A.spw_l - A.spw_w >= 0.02), A)
for t in ["brz", "srednji", "spor"]:
    g = bs_side[bs_side.terc == t]
    print(f"  {t:8s} n={len(g):5d}  pobjede {100 * g.win.mean():5.1f}%  cijena {100 * g.p.mean():5.1f}%  edge {100 * g.res.mean():+5.1f}pp")
fast, slow = bs_side[bs_side.terc == "brz"], bs_side[bs_side.terc == "spor"]
d6a = 100 * (fast.res.mean() - slow.res.mean())
lo, hi = ci_diff(fast, slow)
h1 = 100 * (fast[fast.date < med].res.mean() - slow[slow.date < med].res.mean())
h2 = 100 * (fast[fast.date >= med].res.mean() - slow[slow.date >= med].res.mean())
v = "KANDIDAT" if (d6a >= 3 and lo > 0 and h1 > 0 and h2 > 0) else ("ODBAČENO" if (lo >= -4 and hi <= 4) else "nije potvrđeno")
print(f"  T6a razlika brzi − spori: {d6a:+5.1f}pp [{lo:+5.1f}, {hi:+5.1f}]  polovice {h1:+5.1f} / {h2:+5.1f}  -> {v}")
for surf in ["Hard", "Clay", "Grass"]:
    f, s = fast[fast.surf == surf], slow[slow.surf == surf]
    if len(f) > 30 and len(s) > 30:
        print(f"     {surf}: brzi {100 * f.res.mean():+5.1f} (n {len(f)}) | spori {100 * s.res.mean():+5.1f} (n {len(s)})")

print("\n=== T6b: igrač kojem brzina 'odgovara' (24 mj., ≥ 8 mečeva u istoj i ostalim tercilama, prednost ≥ 2pp) ===")
gf = A.fit_w.notna() & A.fit_l.notna()
fit_side = side_table(gf & (A.fit_w - A.fit_l >= 0.02), gf & (A.fit_l - A.fit_w >= 0.02), A)
e6b = 100 * fit_side.res.mean()
codes = sorted(set(fit_side.code))
fg = dict(tuple(fit_side.groupby("code")))
bsv = []
for _ in range(2000):
    pick = rng.choice(codes, len(codes), replace=True)
    bsv.append(pd.concat([fg[c] for c in pick]).res.mean())
lo, hi = 100 * np.percentile(bsv, 2.5), 100 * np.percentile(bsv, 97.5)
h1, h2 = 100 * fit_side[fit_side.date < med].res.mean(), 100 * fit_side[fit_side.date >= med].res.mean()
# Presuda (ispravak formulacije 13.12.2026 nakon kritičara): interval iznad nule, a edge ispod praga +3pp
# NIJE "odbačeno" nego "ispod praga, nije potvrđeno".
v = ("KANDIDAT" if (e6b >= 3 and lo > 0 and h1 > 0 and h2 > 0)
     else ("ispod praga (+3pp), nije potvrđeno" if lo > 0
           else ("ODBAČENO" if (lo >= -4 and hi <= 4) else "nije potvrđeno")))
print(f"  n={len(fit_side)}  pobjede {100 * fit_side.win.mean():5.1f}%  cijena {100 * fit_side.p.mean():5.1f}%  edge {e6b:+5.1f}pp "
      f"[{lo:+5.1f}, {hi:+5.1f}]  polovice {h1:+5.1f} / {h2:+5.1f}  -> {v}")
for t in ["brz", "srednji", "spor"]:
    g = fit_side[fit_side.terc == t]
    print(f"     {t:8s} n={len(g):5d} edge {100 * g.res.mean():+5.1f}pp")

# PROVJERA KRITIČARA (13.12.2026): T6b samo unutar iste podloge (opis, nakon prve presude — nije novi test)
print("\n=== T6b-podloga (provjera kritičara): 'brzina odgovara' samo unutar iste podloge ===")
gs = A.fit_ws.notna() & A.fit_ls.notna()
fs = side_table(gs & (A.fit_ws - A.fit_ls >= 0.02), gs & (A.fit_ls - A.fit_ws >= 0.02), A)
codes_s = sorted(set(fs.code))
fgs = dict(tuple(fs.groupby("code")))
bss = []
for _ in range(2000):
    pick = rng.choice(codes_s, len(codes_s), replace=True)
    bss.append(pd.concat([fgs[c] for c in pick]).res.mean())
lo_s, hi_s = 100 * np.percentile(bss, 2.5), 100 * np.percentile(bss, 97.5)
print(f"  n={len(fs)}  pobjede {100 * fs.win.mean():5.1f}%  cijena {100 * fs.p.mean():5.1f}%  edge {100 * fs.res.mean():+5.1f}pp "
      f"[{lo_s:+5.1f}, {hi_s:+5.1f}]  polovice {100 * fs[fs.date < med].res.mean():+5.1f} / {100 * fs[fs.date >= med].res.mean():+5.1f}")

# postojanost indeksa: koliko je brzina turnira stabilna iz godine u godinu
Y = S.groupby(["code", "year"]).agg(x=("x_spw", "mean"), n=("x_spw", "count")).reset_index()
Y = Y[Y.n >= 40]
pairs = Y.merge(Y.assign(year=Y.year + 1), on=["code", "year"], suffixes=("", "_prev"))
print(f"\nPostojanost brzine turnira (godina naspram prethodne, ≥ 20 mečeva): r = {np.corrcoef(pairs.x, pairs.x_prev)[0, 1]:+.2f} (n={len(pairs)} turnir-godina)")
