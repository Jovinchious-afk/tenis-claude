# -*- coding: utf-8 -*-
"""Zimska revizija 13.12.2026 — T7: preokreti u tie-breaku (13.12.2026 19:28).

Pragovi: PRAGOVI_REVIZIJA_2026-12-13.md, T7 i DODATAK (zapisano prije berbe).
Podaci: .cache/rev_2026-12-13/pbp (r_tb_berba.py; RapidAPI poen po poen, ATP tour 2025-01 – 2026-11)
+ .cache/lab_2026-12-13/td_joined.pkl (tennis-data 2026 s cijenom) za test naspram cijene.
    python revizije/2026-12-13/skripte/r_tb.py
"""
import json
import math
import os
import re
import sys
from collections import defaultdict

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
PBP = os.path.join(ROOT, ".cache", "rev_2026-12-13", "pbp")
sys.path.insert(0, os.path.join(ROOT, "revizije", "2026-09-27", "skripte"))
import lab_data as L  # noqa: E402

rng = np.random.default_rng(7)
meta = json.load(open(os.path.join(PBP, "_matches.json"), encoding="utf-8"))
PT = re.compile(r"(\d+)\s*:\s*(\d+)")

tbs = []        # jedan redak = jedna strana jednog tie-breaka
bad = {"nepotpun": 0, "orijentacija": 0, "bez_seta": 0}


def _valid_end(a, b):
    """Je li (a, b) kraj tie-breaka: pobjednik >= 7 (ili 10) i razlika >= 2."""
    w, l = max(a, b), min(a, b)
    return w >= 7 and w - l >= 2 and (w == 7 or w - l == 2 or (w == 10 and l <= 8))


def _seq_ok(pts):
    """Svaki korak dodaje točno jedan poen (počevši od 0:0)."""
    prev = (0, 0)
    for x in pts:
        if (x[0] + x[1]) - (prev[0] + prev[1]) != 1 or x[0] < prev[0] or x[1] < prev[1]:
            return False
        prev = x
    return True


# ČITANJE ZAPISA (13.12.2026, nakon provjere na prvih 200 datoteka): zapis tie-breaka često NEMA zadnji
# (pobjednički) poen, ponegdje je okrenut (igrač2:igrač1) ili ima rupe. Pobjednik se zato uzima iz
# rezultata SETA (7 gemova), zadnji poen se nadopuni pobjedniku, a slijed mora rasti točno za jedan poen;
# inače se zapis odbacuje (ne nagađa se).
for k, m in meta.items():
    if k.startswith("_") or m.get("rankId") not in (2, 3, 4, 7):
        continue
    f = os.path.join(PBP, k.replace("/", "_") + ".json")
    if not os.path.exists(f):
        continue
    d = json.load(open(f, encoding="utf-8"))
    mt = d.get("meta") or {}
    p1, p2 = (mt.get("player1") or {}).get("id"), (mt.get("player2") or {}).get("id")
    n1, n2 = (mt.get("player1") or {}).get("name"), (mt.get("player2") or {}).get("name")
    for s in ((d.get("result") or {}).get("sets") or []):
        sc = re.match(r"\s*(\d+)\s*-\s*(\d+)", str(s.get("setScore") or ""))
        for g in s.get("games") or []:
            if not g.get("tiebreak"):
                continue
            if not sc or {int(sc.group(1)), int(sc.group(2))} != {6, 7}:
                bad["bez_seta"] += 1
                continue
            set1 = int(sc.group(1)) == 7          # igrač1 je dobio set (dakle i tie-break)
            raw = [(int(a), int(b)) for a, b in PT.findall(str(g.get("fifteens_content") or ""))]
            pts = []
            for x in raw:                          # makni uzastopne duplikate
                if not pts or pts[-1] != x:
                    pts.append(x)
            chosen = None
            for orient in (pts, [(b, a) for a, b in pts]):
                if not orient or not _seq_ok(orient):
                    continue
                a, b = orient[-1]
                if _valid_end(a, b) and ((a > b) == set1):
                    chosen = orient
                    break
                fin = (a + 1, b) if set1 else (a, b + 1)
                if _valid_end(*fin) and ((fin[0] > fin[1]) == set1):
                    chosen = orient + [fin]
                    break
            if chosen is None:
                bad["nepotpun" if not (pts and _seq_ok(pts)) else "orijentacija"] += 1
                continue
            a, b = chosen[-1]
            target = 10 if (max(a, b) == 10 and min(a, b) <= 8) else 7
            for side, me_i, pid, name in ((1, 0, p1, n1), (2, 1, p2, n2)):
                mx, sp = 0, False
                for x in [(0, 0)] + chosen[:-1]:   # stanje PRIJE svakog poena (zadnji poen ne mijenja zaostatak pobjednika)
                    me, op = x[me_i], x[1 - me_i]
                    mx = max(mx, op - me)
                    if op >= target - 1 and op > me:
                        sp = True
                won = set1 if side == 1 else (not set1)
                tbs.append((m["date"], m.get("tid"), pid, name, mx, sp, 1.0 if won else 0.0, target))
T = pd.DataFrame(tbs, columns=["date", "tid", "pid", "name", "maxdef", "setpt", "won", "target"])
T["date"] = pd.to_datetime(T.date)
T["year"] = T.date.dt.year
# Ispravak oznake (13.12.2026): broje se datoteke poen po poen s barem jednim pročitanim tie-breakom
# (prije je pisalo "mečeva", a brojale su se skupine dan+turnir).
_n_files = sum(1 for k, m in meta.items() if not k.startswith("_") and m.get("rankId") in (2, 3, 4, 7)
               and os.path.exists(os.path.join(PBP, k.replace("/", "_") + ".json")))
print(f"tie-breakova: {len(T) // 2} (strana {len(T)}) | odbačeno: {bad} | mečeva s poen-po-poen zapisom: {_n_files}")

print("\n=== OPIS: postotak osvojenih tie-breakova po najvećem zaostatku ===")
T["dk"] = T.maxdef.clip(upper=5)
for k, g in T.groupby("dk"):
    print(f"  najveći zaostatak {('≥' if k == 5 else ' ') + str(k)} poena: n={len(g):5d}  osvojeno {100 * g.won.mean():5.1f}%")
g = T[T.setpt]
print(f"  spašena barem jedna set-lopta protivnika:  n={len(g):5d}  osvojeno {100 * g.won.mean():5.1f}%")
base = T.groupby("dk").won.mean().to_dict()
T["exp"] = T.dk.map(base)

# postojanost: preokret iznad očekivanog (zaostatak >= 2), 2025 naspram 2026
C = T[T.maxdef >= 2]
agg = C.groupby(["pid", "year"]).agg(n=("won", "size"), w=("won", "sum"), e=("exp", "sum"), name=("name", "first")).reset_index()
agg["res"] = (agg.w - agg.e) / agg.n
p25, p26 = agg[(agg.year == 2025) & (agg.n >= 5)], agg[(agg.year == 2026) & (agg.n >= 5)]
P = p25.merge(p26, on="pid", suffixes=("_25", "_26"))


def rci(x, y):
    r = float(np.corrcoef(x, y)[0, 1])
    se = 1 / math.sqrt(max(len(x) - 3, 1))
    z = math.atanh(r)
    return r, math.tanh(z - 1.96 * se), math.tanh(z + 1.96 * se)


if len(P) >= 10:
    r, lo, hi = rci(P.res_25, P.res_26)
    print(f"\n=== POSTOJANOST: preokret iznad očekivanog 2025 -> 2026 (igrači s ≥ 5 situacija u obje): "
          f"r = {r:+.2f} [{lo:+.2f}, {hi:+.2f}], n = {len(P)} igrača")
# usporedba: ukupni postotak osvojenih TB i (kontrola) postotak osvojenih TB bez zaostatka
for lbl, sub in (("svi tie-breakovi", T), ("TB bez zaostatka ≥ 2", T[T.maxdef < 2])):
    a = sub.groupby(["pid", "year"]).agg(n=("won", "size"), w=("won", "mean")).reset_index()
    a25, a26 = a[(a.year == 2025) & (a.n >= 8)], a[(a.year == 2026) & (a.n >= 8)]
    pp = a25.merge(a26, on="pid", suffixes=("_25", "_26"))
    if len(pp) >= 10:
        r, lo, hi = rci(pp.w_25, pp.w_26)
        print(f"    za usporedbu — {lbl}: r = {r:+.2f} [{lo:+.2f}, {hi:+.2f}], n = {len(pp)} igrača (≥ 8 TB u obje godine)")

# najbolji i najlošiji "preokretači" 2025–2026 (samo opis)
tot = C.groupby("pid").agg(n=("won", "size"), w=("won", "sum"), e=("exp", "sum"), name=("name", "first"))
tot = tot[tot.n >= 12]
tot["visak"] = 100 * (tot.w - tot.e) / tot.n
print("\n  Opis (≥ 12 situacija sa zaostatkom ≥ 2, 2025–2026) — najviše iznad očekivanog:")
for r in tot.sort_values("visak", ascending=False).head(6).itertuples():
    print(f"    {r.name[:24]:24s} {int(r.w):3d}/{r.n:<3d} očekivano {r.e:5.1f}  višak {r.visak:+5.1f}pp")
print("  ... najviše ispod očekivanog:")
for r in tot.sort_values("visak").head(6).itertuples():
    print(f"    {r.name[:24]:24s} {int(r.w):3d}/{r.n:<3d} očekivano {r.e:5.1f}  višak {r.visak:+5.1f}pp")

# ---------------- T7 naspram cijene: glavni ždrijeb 2026 (tennis-data)
td = pd.read_pickle(os.path.join(ROOT, ".cache", "lab_2026-12-13", "td_joined.pkl"))
td = td[td.Date >= "2026-01-01"].copy()
names = T.groupby("pid").name.first().to_dict()
lett = {pid: L.letters(n) for pid, n in names.items() if n}


def find_pid(key):
    c = [pid for pid, full in lett.items() if L.full_matches_td(full, key)]
    return c[0] if len(c) == 1 else None


hist = defaultdict(list)
for r in C.itertuples(index=False):
    hist[r.pid].append((r.date, r.won, r.exp))


def comeback(pid, D):
    v = [x for x in hist.get(pid, []) if D - pd.Timedelta(days=365) <= x[0] < D - pd.Timedelta(days=2)]
    if len(v) < 5:
        return np.nan
    n = len(v)
    return (sum(x[1] for x in v) - sum(x[2] for x in v)) / n * n / (n + 10)


rows = []
for r in td.itertuples(index=False):
    pw, pl = find_pid(r.wkey), find_pid(r.lkey)
    if pw is None or pl is None:
        continue
    cw, cl = comeback(pw, r.Date), comeback(pl, r.Date)
    if np.isnan(cw) or np.isnan(cl) or cw == cl:
        continue
    if cw > cl:
        rows.append((r.Date, r.Tournament, 1.0, r.p_fair))
    else:
        rows.append((r.Date, r.Tournament, 0.0, 1 - r.p_fair))
S = pd.DataFrame(rows, columns=["date", "tour", "win", "p"])
if len(S):
    S["res"] = S.win - S.p
    med = S.date.median()
    by = S.groupby("tour").res.agg(["sum", "count"])
    bs = []
    for _ in range(2000):
        i = rng.integers(0, len(by), len(by))
        bs.append(by["sum"].values[i].sum() / by["count"].values[i].sum())
    lo, hi = 100 * np.percentile(bs, 2.5), 100 * np.percentile(bs, 97.5)
    e = 100 * S.res.mean()
    h1, h2 = 100 * S[S.date < med].res.mean(), 100 * S[S.date >= med].res.mean()
    v = "KANDIDAT" if (e >= 3 and lo > 0 and h1 > 0 and h2 > 0) else ("ODBAČENO" if (lo >= -4 and hi <= 4) else "nije potvrđeno")
    print(f"\n=== T7 naspram cijene (2026, glavni ždrijeb): strana s boljim preokretima u 365 d ===")
    print(f"  n={len(S)}  pobjede {100 * S.win.mean():5.1f}%  cijena {100 * S.p.mean():5.1f}%  edge {e:+5.1f}pp [{lo:+5.1f}, {hi:+5.1f}]  "
          f"polovice {h1:+5.1f} / {h2:+5.1f}  -> {v}")
else:
    print("\nT7: nema mečeva s dovoljno podataka za oba igrača.")
