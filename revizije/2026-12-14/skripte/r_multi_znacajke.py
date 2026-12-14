# -*- coding: utf-8 -*-
"""Višefaktorski laboratorij, korak 1: značajke za svaki meč (14.12.2026 10:59).

Korisnik 14.12.2026: "zar stvarno iz tih podataka ne možemo ništa isčitati? možeš li napraviti
detaljnije analize, višefaktorske i viševarijabilne?" Pragovi su zapisani PRIJE ovog koda:
revizije/2026-12-14/PRAGOVI_VISEFAKTORSKI_2026-12-14.md (14.12.2026 10:55).

Ulaz: .cache/lab_2026-12-13/{tml,td_joined}.pkl (povijesni laboratorij iz revizije 13.12.2026).
Izlaz: .cache/lab_2026-12-14/multi_znacajke.pkl — jedan redak po meču tennis-data 2022.–2026.
Strana A je NASUMIČNO pobjednik ili poraženi (sjeme 1412); y = 1 ako je A pobijedio.

Zaštita od curenja (vidi PRAGOVE):
  - ELO prije meča: svi TML mečevi kronološki (datum, runda); zapisuje se stanje PRIJE retka;
  - prozori (servis/povrat, forma, tie-break, sezona, H2H, zajednički protivnici) bez ISTOG turnira;
  - umor smije vidjeti prethodne runde istog turnira (runda manja od trenutne);
  - H2H bez susreta ±3 dana; povijest turnira i brzina terena samo iz prethodnih godina.
Ništa se ne sprema u bazu i ne zove se nijedan API.
    python revizije/2026-12-14/skripte/r_multi_znacajke.py
"""
import math
import os
import re
import sys
import time

import numpy as np
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
LAB_IN = os.path.join(ROOT, ".cache", "lab_2026-12-13")
LAB_OUT = os.path.join(ROOT, ".cache", "lab_2026-12-14")
EPOCH = pd.Timestamp("1970-01-01")
TOUR = {"G", "M", "A", "250", "500", "F", "O"}          # ATP razine (bez Davis Cupa D i Challengera C)
SET_RE = re.compile(r"^(\d+)-(\d+)(?:\((\d+)\))?$")
HIST_VAL = {"SF": 3, "QF": 2, "R16": 1}
t0 = time.time()


def parse_score(score: str, best_of) -> tuple:
    """Iz perspektive POBJEDNIKA (TML piše pobjednik-prvi): setovi, tie-breakovi odigrani / dobiveni,
    odlučujući set odigran (samo završeni mečevi), je li meč predan ili bez borbe."""
    s = str(score or "")
    up = s.upper()
    unfinished = any(k in up for k in ("RET", "W/O", "DEF", "ABD", "UNP", "WALKOVER"))
    sets = tbp = tbw = 0
    for tok in s.split():
        m = SET_RE.match(tok.strip("[]"))
        if not m:
            continue
        a, b = int(m.group(1)), int(m.group(2))
        sets += 1
        if (a, b) in ((7, 6), (6, 7)):
            tbp += 1
            tbw += int(a > b)
    try:
        bo = int(best_of)
    except (TypeError, ValueError):
        bo = 3
    bo = bo if bo in (3, 5) else 3
    dec = int((not unfinished) and sets == bo)
    return sets, tbp, tbw, dec, int("W/O" in up or "WALKOVER" in up)


# ── 1. Učitavanje ─────────────────────────────────────────────────────────────────────────────────
tml = pd.read_pickle(os.path.join(LAB_IN, "tml.pkl"))
td = pd.read_pickle(os.path.join(LAB_IN, "td_joined.pkl"))
n_td0 = len(td)
td = td[td.tml_idx.notna()].copy()
td["tml_idx"] = td.tml_idx.astype(int)
dup = td.tml_idx.duplicated(keep="first")
print(f"tennis-data: {n_td0} mečeva, spojeno s TML-om {len(td)}, duplikata tml_idx {int(dup.sum())} (izbačeni)")
td = td[~dup].reset_index(drop=True)

N = len(tml)
exact = dict(zip(td.tml_idx, td.Date))
dates = tml.approx_date.copy()
dates.loc[list(exact)] = list(exact.values())
day = ((dates - EPOCH).dt.days).to_numpy()
rord = tml.rord.to_numpy(dtype=float)
order = np.lexsort((rord, day))
surf = tml.surface.fillna("Hard").replace({"Carpet": "Hard"}).astype(str).to_numpy()
wid = tml.winner_id.to_numpy()
lid = tml.loser_id.to_numpy()
tid = tml.tourney_id.astype(str).to_numpy()
code = np.array([t.split("-", 1)[1] if "-" in t else t for t in tid])
yr = tml.t_start.dt.year.to_numpy()
lvl = tml.tourney_level.astype(str).to_numpy()
src = tml.src.astype(str).to_numpy()
rnd = tml["round"].astype(str).to_numpy()
parsed = [parse_score(s, b) for s, b in zip(tml.score.to_numpy(), tml.best_of.to_numpy())]
sets_, tbp_, tbw_, dec_, walk_ = (np.array(x) for x in zip(*parsed))


def num(col):
    return pd.to_numeric(tml[col], errors="coerce").to_numpy(dtype=float)


w_svpt, l_svpt = num("w_svpt"), num("l_svpt")
w_spw, l_spw = num("w_1stWon") + num("w_2ndWon"), num("l_1stWon") + num("l_2ndWon")
minutes = num("minutes")
min_est = np.where(np.isnan(minutes), sets_ * 38.0, minutes)       # nedostaje 2–9% → ~38 min po setu

# ── 2. ELO prije meča (ukupni i po podlozi), kronološki ─────────────────────────────────────────
def kf(n):
    return 250.0 / ((n + 5) ** 0.4)


elo, nm, elos, nms = {}, {}, {}, {}
pre = np.full((N, 6), np.nan)          # w_elo, l_elo, w_elo_s, l_elo_s, w_n, l_n
for i in order:
    w, l = wid[i], lid[i]
    if w != w or l != l:
        continue
    s = surf[i]
    ew, el = elo.get(w, 1500.0), elo.get(l, 1500.0)
    sw, sl = elos.get((w, s), 1500.0), elos.get((l, s), 1500.0)
    pre[i] = (ew, el, sw, sl, nm.get(w, 0), nm.get(l, 0))
    if walk_[i]:
        continue
    nw, nl = nm.get(w, 0), nm.get(l, 0)
    pw = 1.0 / (1.0 + 10 ** ((el - ew) / 400.0))
    elo[w], elo[l] = ew + kf(nw) * (1 - pw), el - kf(nl) * (1 - pw)
    nm[w], nm[l] = nw + 1, nl + 1
    nsw, nsl = nms.get((w, s), 0), nms.get((l, s), 0)
    ps = 1.0 / (1.0 + 10 ** ((sl - sw) / 400.0))
    elos[(w, s)], elos[(l, s)] = sw + kf(nsw) * (1 - ps), sl - kf(nsl) * (1 - ps)
    nms[(w, s)], nms[(l, s)] = nsw + 1, nsl + 1
print(f"ELO: {len(elo)} igrača ({time.time() - t0:.0f} s)")

# ── 3. Povijest po igraču (numpy nizovi, kronološki) ─────────────────────────────────────────────
side_vals = {
    "won": (np.ones(N), np.zeros(N)),
    "svpt": (np.nan_to_num(w_svpt), np.nan_to_num(l_svpt)),
    "spw": (np.nan_to_num(w_spw), np.nan_to_num(l_spw)),
    "fin": (np.nan_to_num(num("w_1stIn")), np.nan_to_num(num("l_1stIn"))),
    "ace": (np.nan_to_num(num("w_ace")), np.nan_to_num(num("l_ace"))),
    "df": (np.nan_to_num(num("w_df")), np.nan_to_num(num("l_df"))),
    "bps": (np.nan_to_num(num("w_bpSaved")), np.nan_to_num(num("l_bpSaved"))),
    "bpf": (np.nan_to_num(num("w_bpFaced")), np.nan_to_num(num("l_bpFaced"))),
    "osvpt": (np.nan_to_num(l_svpt), np.nan_to_num(w_svpt)),
    "ospw": (np.nan_to_num(l_spw), np.nan_to_num(w_spw)),
    "tbw": (tbw_.astype(float), (tbp_ - tbw_).astype(float)),
    "decw": (dec_.astype(float), np.zeros(N)),
    "own_elo": (pre[:, 0], pre[:, 1]),
    "opp_elo": (pre[:, 1], pre[:, 0]),
}
ok_svpt_w = np.nan_to_num(w_svpt) > 0
ok_svpt_l = np.nan_to_num(l_svpt) > 0
ent_i, ent_s = {}, {}
for i in order:
    for pid, s_ in ((wid[i], 0), (lid[i], 1)):
        if pid != pid:
            continue
        ent_i.setdefault(pid, []).append(i)
        ent_s.setdefault(pid, []).append(s_)

hist = {}
for pid, idx in ent_i.items():
    idx = np.array(idx)
    sd = np.array(ent_s[pid])
    H = {"i": idx, "day": day[idx], "tid": tid[idx], "rord": rord[idx], "yr": yr[idx], "lvl": lvl[idx],
         "src": src[idx], "rnd": rnd[idx], "code": code[idx], "walk": walk_[idx].astype(bool),
         "sets": sets_[idx].astype(float),
         "tbp": tbp_[idx].astype(float), "dec": dec_[idx].astype(float), "min": min_est[idx],
         "opp": np.where(sd == 0, lid[idx], wid[idx]),
         "stat_ok": np.where(sd == 0, ok_svpt_w[idx] & ok_svpt_l[idx], ok_svpt_l[idx] & ok_svpt_w[idx])}
    for k, (a, b) in side_vals.items():
        H[k] = np.where(sd == 0, a[idx], b[idx])
    hist[pid] = H
print(f"povijest: {len(hist)} igrača ({time.time() - t0:.0f} s)")

# Prosjeci toura za stezanje (2015.–2021., prije laboratorija — bez ikakvog curenja)
base = (tml.src == "main") & tml.tourney_level.isin(TOUR) & (yr >= 2015) & (yr <= 2021) & ok_svpt_w & ok_svpt_l
B_SPW = float((w_spw[base].sum() + l_spw[base].sum()) / (w_svpt[base].sum() + l_svpt[base].sum()))
B_ACE = float((num("w_ace")[base].sum() + num("l_ace")[base].sum()) / (w_svpt[base].sum() + l_svpt[base].sum()))
B_DF = float((num("w_df")[base].sum() + num("l_df")[base].sum()) / (w_svpt[base].sum() + l_svpt[base].sum()))
B_FIN = float((num("w_1stIn")[base].sum() + num("l_1stIn")[base].sum()) / (w_svpt[base].sum() + l_svpt[base].sum()))
B_BPS = float((num("w_bpSaved")[base].sum() + num("l_bpSaved")[base].sum())
              / (num("w_bpFaced")[base].sum() + num("l_bpFaced")[base].sum()))
print(f"prosjeci toura 2015–21: servis {B_SPW:.3f}, as {B_ACE:.3f}, dvostruka {B_DF:.3f}, "
      f"prvi u igri {B_FIN:.3f}, spašene BP {B_BPS:.3f}")

# ── 4. Brzina terena: višak asova / poena na servisu po turniru, prethodna 3 izdanja ─────────────
st = pd.DataFrame({"yr": yr, "w": wid, "l": lid, "wa": num("w_ace"), "la": num("l_ace"), "ws": w_svpt,
                   "ls": l_svpt, "wp": w_spw, "lp": l_spw, "code": code, "lvl": lvl, "src": src})
st = st[(st.ws > 20) & (st.ls > 20)].copy()
srv = pd.concat([st[["yr", "w", "wa", "ws", "wp"]].set_axis(["yr", "pid", "a", "s", "p"], axis=1),
                 st[["yr", "l", "la", "ls", "lp"]].set_axis(["yr", "pid", "a", "s", "p"], axis=1)])
ret = pd.concat([st[["yr", "l", "wa", "ws", "wp"]].set_axis(["yr", "pid", "a", "s", "p"], axis=1),
                 st[["yr", "w", "la", "ls", "lp"]].set_axis(["yr", "pid", "a", "s", "p"], axis=1)])
K_P = 300.0
gs_ = {k: (v.a, v.s, v.p) for k, v in srv.groupby(["pid", "yr"])[["a", "s", "p"]].sum().iterrows()}
gr_ = {k: (v.a, v.s, v.p) for k, v in ret.groupby(["pid", "yr"])[["a", "s", "p"]].sum().iterrows()}
mt = st[(st.src == "main") & st.lvl.isin(TOUR)]
_g = mt.groupby("yr")[["wa", "la", "ws", "ls", "wp", "lp"]].sum()
tour_y = {y: ((v.wa + v.la) / (v.ws + v.ls), (v.wp + v.lp) / (v.ws + v.ls)) for y, v in _g.iterrows()}


def rate(tab, pid, y, col, prior):
    v = tab.get((pid, y))
    if v is None:
        return prior
    return ((v[0] if col == "a" else v[2]) + K_P * prior) / (v[1] + K_P)


pace_rows = []
for r in mt.itertuples(index=False):
    if r.yr not in tour_y:
        continue
    ta, tp = tour_y[r.yr]
    for sv, rt, a, s, p in ((r.w, r.l, r.wa, r.ws, r.wp), (r.l, r.w, r.la, r.ls, r.lp)):
        ea = rate(gs_, sv, r.yr, "a", ta) + rate(gr_, rt, r.yr, "a", ta) - ta
        ep = rate(gs_, sv, r.yr, "p", tp) + rate(gr_, rt, r.yr, "p", tp) - tp
        pace_rows.append((r.code, r.yr, a / s - ea, p / s - ep))
pace_df = pd.DataFrame(pace_rows, columns=["code", "yr", "xa", "xp"]).groupby(["code", "yr"]).agg(
    xa=("xa", "mean"), xp=("xp", "mean"), n=("xa", "size"))
pace_map = {k: (v.xa, v.xp, v.n) for k, v in pace_df.iterrows()}


def pace(c, y):
    vals = [pace_map[(c, yy)] for yy in (y - 3, y - 2, y - 1) if (c, yy) in pace_map]
    if not vals:
        return np.nan, np.nan, 0
    n = sum(v[2] for v in vals)
    return (sum(v[0] * v[2] for v in vals) / n, sum(v[1] * v[2] for v in vals) / n, len(vals))


print(f"brzina terena: {len(pace_map)} izdanja turnira ({time.time() - t0:.0f} s)")

# ── 5. Značajke po strani ────────────────────────────────────────────────────────────────────────
def shr(x, n, prior, k):
    return (x + k * prior) / (n + k)


def side_feats(pid, i, D, other):
    """Sve osobine igrača `pid` prije meča (TML redak i, datum D u danima)."""
    f = {}
    H = hist.get(pid)
    T, R, Y, C = tid[i], rord[i], yr[i], code[i]
    if H is None:
        return f
    hi = int(np.searchsorted(H["day"], D, side="left"))
    d, t_, r_ = H["day"][:hi], H["tid"][:hi], H["rord"][:hi]
    prev = (t_ != T) | (r_ < R)                      # prethodne runde istog turnira smiju (umor)
    other_t = t_ != T                                # prozori: bez istog turnira
    nw = ~H["walk"][:hi]
    # Umor i odmor
    pv = np.flatnonzero(prev & nw)
    if len(pv):
        last = pv[-1]
        f["rest"] = float(min(D - d[last], 60))
        f["last_min"] = float(H["min"][last]) if D - d[last] <= 14 else 0.0
        f["last_dec"] = float(H["dec"][last]) if D - d[last] <= 7 else 0.0
    else:
        f["rest"], f["last_min"], f["last_dec"] = 60.0, 0.0, 0.0
    f["lay21"] = float(f["rest"] >= 21)
    m7 = prev & nw & (d >= D - 7)
    m14 = prev & nw & (d >= D - 14)
    f["m7"], f["m14"] = float(m7.sum()), float(m14.sum())
    f["min7"] = float(H["min"][:hi][m7].sum())
    # Prozor 52 tjedna (bez istog turnira)
    w52 = other_t & nw & (d >= D - 364)
    sl = np.flatnonzero(w52 & H["stat_ok"][:hi])
    sv = H["svpt"][:hi][sl].sum()
    osv = H["osvpt"][:hi][sl].sum()
    f["spw"] = shr(H["spw"][:hi][sl].sum(), sv, B_SPW, 200.0)
    f["rpw"] = shr(osv - H["ospw"][:hi][sl].sum(), osv, 1 - B_SPW, 200.0)
    f["ace"] = shr(H["ace"][:hi][sl].sum(), sv, B_ACE, 300.0)
    f["dfr"] = shr(H["df"][:hi][sl].sum(), sv, B_DF, 300.0)
    f["fin"] = shr(H["fin"][:hi][sl].sum(), sv, B_FIN, 300.0)
    f["bps"] = shr(H["bps"][:hi][sl].sum(), H["bpf"][:hi][sl].sum(), B_BPS, 30.0)
    f["sv_n"] = float(sv)
    ww = np.flatnonzero(w52)
    f["tb"] = shr(H["tbw"][:hi][ww].sum(), H["tbp"][:hi][ww].sum(), 0.5, 8.0) - 0.5
    f["tb_n"] = float(H["tbp"][:hi][ww].sum())
    f["dec"] = shr(H["decw"][:hi][ww].sum(), H["dec"][:hi][ww].sum(), 0.5, 6.0) - 0.5
    f["act52"] = float(len(ww))
    # Forma (bez istog turnira, bez predanih bez borbe)
    fm = np.flatnonzero(other_t & nw)
    won, oe, me = H["won"][:hi], H["opp_elo"][:hi], H["own_elo"][:hi]
    exp = 1.0 / (1.0 + 10 ** ((oe - me) / 400.0))
    exp = np.where(np.isnan(exp), 0.5, exp)
    l10, l20 = fm[-10:], fm[-20:]
    f["form10"] = float(won[l10].mean()) if len(l10) else 0.5
    f["fres10"] = float((won[l10] - exp[l10]).sum()) if len(l10) else 0.0
    f["fres20"] = float((won[l20] - exp[l20]).sum()) if len(l20) else 0.0
    f["oelo10"] = float(np.nanmean(oe[l10])) if len(l10) else 1500.0
    # Sezona, GS polufinala, povijest ovog turnira
    tourm = np.isin(H["lvl"][:hi], list(TOUR)) & (H["src"][:hi] == "main")
    f["sw"] = float((other_t & nw & tourm & (H["yr"][:hi] == Y) & (won == 1)).sum())
    f["gssf"] = float((other_t & (H["lvl"][:hi] == "G") & (H["rnd"][:hi] == "SF")).sum())
    best = np.nan
    ed = np.flatnonzero((H["code"][:hi] == C) & (H["yr"][:hi] >= Y - 3) & (H["yr"][:hi] <= Y - 1)
                        & (H["src"][:hi] == "main"))
    for j in ed:
        rj = H["rnd"][:hi][j]
        v = (5 if won[j] else 4) if rj == "F" else HIST_VAL.get(rj, 0)
        best = v if best != best else max(best, v)
    f["thist"] = 0.0 if best != best else float(best)
    f["tplayed"] = float(best == best)
    # Zajednički protivnici i H2H (zasebno, trebaju obje strane)
    f["_w52_opp"] = H["opp"][:hi][ww]
    f["_w52_won"] = won[ww]
    h = np.flatnonzero(other_t & nw & (H["opp"][:hi] == other) & (np.abs(d - D) > 3))
    f["_h2h_n"], f["_h2h_w"] = float(len(h)), float(won[h].sum())
    return f


def co_score(fa, fb, a, b):
    def shares(op, wn, excl):
        out = {}
        for o, w in zip(op, wn):
            if o == excl or o != o:
                continue
            s = out.setdefault(o, [0, 0])
            s[0] += w
            s[1] += 1
        return {o: s[0] / s[1] for o, s in out.items()}
    sa = shares(fa.get("_w52_opp", []), fa.get("_w52_won", []), b)
    sb = shares(fb.get("_w52_opp", []), fb.get("_w52_won", []), a)
    com = set(sa) & set(sb)
    if not com:
        return 0.0, 0.0
    return float(np.mean([sa[o] - sb[o] for o in com])), float(len(com))


SIDE_KEYS = ["rest", "last_min", "last_dec", "lay21", "m7", "m14", "min7", "spw", "rpw", "ace", "dfr", "fin",
             "bps", "sv_n", "tb", "tb_n", "dec", "act52", "form10", "fres10", "fres20", "oelo10", "sw", "gssf",
             "thist", "tplayed"]
rng = np.random.default_rng(1412)
flip = rng.random(len(td)) < 0.5
w_entry = tml.winner_entry.astype(str).str.upper().to_numpy()
l_entry = tml.loser_entry.astype(str).str.upper().to_numpy()
w_age, l_age = num("winner_age"), num("loser_age")
w_ht, l_ht = num("winner_ht"), num("loser_ht")
w_hand = tml.winner_hand.astype(str).to_numpy()
l_hand = tml.loser_hand.astype(str).to_numpy()
w_ioc = tml.winner_ioc.astype(str).to_numpy()
l_ioc = tml.loser_ioc.astype(str).to_numpy()

rows = []
for k, r in enumerate(td.itertuples(index=False)):
    i = r.tml_idx
    D = int((r.Date - EPOCH).days)
    w, l = wid[i], lid[i]
    fw, fl = side_feats(w, i, D, l), side_feats(l, i, D, w)
    co, co_n = co_score(fw, fl, w, l)
    pa_, pp_, pn_ = pace(code[i], yr[i])
    wr = pd.to_numeric(r.WRank, errors="coerce")
    lr = pd.to_numeric(r.LRank, errors="coerce")
    wpt = pd.to_numeric(r.WPts, errors="coerce")
    lpt = pd.to_numeric(r.LPts, errors="coerce")
    side = {
        "W": dict(fw, elo=pre[i, 0], elo_s=pre[i, 2], n_elo=pre[i, 4], rank=wr if wr == wr else 2000.0,
                  pts=wpt if wpt == wpt else 0.0, q=float(w_entry[i] == "Q"), ll=float(w_entry[i] == "LL"),
                  wc=float(w_entry[i] == "WC"), age=w_age[i], ht=w_ht[i], lefty=float(w_hand[i] == "L"),
                  home=float(w_ioc[i] == r.country), odds_ps=r.PSW, odds_avg=r.AvgW, odds_max=r.MaxW),
        "L": dict(fl, elo=pre[i, 1], elo_s=pre[i, 3], n_elo=pre[i, 5], rank=lr if lr == lr else 2000.0,
                  pts=lpt if lpt == lpt else 0.0, q=float(l_entry[i] == "Q"), ll=float(l_entry[i] == "LL"),
                  wc=float(l_entry[i] == "WC"), age=l_age[i], ht=l_ht[i], lefty=float(l_hand[i] == "L"),
                  home=float(l_ioc[i] == r.country), odds_ps=r.PSL, odds_avg=r.AvgL, odds_max=r.MaxL),
    }
    a_, b_ = ("L", "W") if flip[k] else ("W", "L")
    A, B = side[a_], side[b_]
    h2h_n = fw["_h2h_n"] if "_h2h_n" in fw else 0.0
    h2h_wa = (fw.get("_h2h_w", 0.0) if a_ == "W" else fl.get("_h2h_w", 0.0))
    row = {"date": r.Date, "year": r.Date.year, "tid": tid[i], "tname": r.Tournament, "series": r.Series,
           "surface": r.Surface, "indoor": float(r.Court == "Indoor"),
           "bo5": np.nan,
           "rord": rord[i], "y": 0.0 if flip[k] else 1.0,
           "pA": (1 - r.p_fair) if flip[k] else r.p_fair, "fair_src": r.fair_src,
           "pace_a": pa_, "pace_p": pp_, "pace_n": float(pn_),
           "co": co if a_ == "W" else -co, "co_n": co_n,
           "h2h_n": h2h_n, "h2h": ((h2h_wa + 1.0) / (h2h_n + 2.0) - 0.5) if h2h_n else 0.0}
    for key in SIDE_KEYS + ["elo", "elo_s", "n_elo", "rank", "pts", "q", "ll", "wc", "age", "ht", "lefty",
                            "home", "odds_ps", "odds_avg", "odds_max"]:
        row["A_" + key] = A.get(key, np.nan)
        row["B_" + key] = B.get(key, np.nan)
    rows.append(row)
    if k % 3000 == 0:
        print(f"  {k}/{len(td)} ({time.time() - t0:.0f} s)")

out = pd.DataFrame(rows)
out["bo5"] = td["Best of"].fillna(3).to_numpy() == 5
out["bo5"] = out["bo5"].astype(float)
os.makedirs(LAB_OUT, exist_ok=True)
out.to_pickle(os.path.join(LAB_OUT, "multi_znacajke.pkl"))
print(f"spremljeno: {len(out)} mečeva, {out.shape[1]} stupaca ({time.time() - t0:.0f} s)")

# ── 6. Tihi null: popunjenost i zadane vrijednosti ───────────────────────────────────────────────
print("\nPOPUNJENOST (udio praznih / udio nula) po stupcu:")
for c in out.columns:
    if c in ("date", "tid", "tname", "series", "surface", "fair_src"):
        continue
    v = pd.to_numeric(out[c], errors="coerce")
    print(f"  {c:12s} prazno {v.isna().mean():6.1%}  nula {(v == 0).mean():6.1%}  sred {v.mean():9.3f}")
print(f"ELO bez povijesti (n_elo = 0): A {float((out.A_n_elo == 0).mean()):.1%}, "
      f"B {float((out.B_n_elo == 0).mean()):.1%}")
print(f"udio y=1 (A pobijedio): {out.y.mean():.3f}; prosjek cijene A: {out.pA.mean():.3f}")
