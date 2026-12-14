# -*- coding: utf-8 -*-
"""Gotove provjere za skeptika i /mjerenje (14.12.2026 15:24) — sve standardne provjere na jednoj datoteci.

Nastalo uz "Skeptik v2" (korisnik 14.12.2026: "istančaj skeptika sa svim preporukama"). Do sada je
skeptik provjere samo predlagao (npr. permutaciju za K28), a pozivatelj ih je morao pisati i pokretati.

Svaki redak datoteke = jedna strana jednog meča (npr. naš pick ili favorit kvote). Stupci se zadaju imenom:
    python provjere.py --datoteka X.pkl --ishod won --cijena p [--skupina flag] [--klaster turnir]
                       [--datum date] [--kvota odds] [--x varijabla] [--filtar "date >= '2026-08-08'"]
    python provjere.py --p-vrijednosti 0.01,0.04,0.20      # Holm i BH (višestruko testiranje)
    python provjere.py --samotest                          # provjera samog alata na umjetnim podacima

  --ishod   1 = ta strana je pobijedila, 0 = izgubila
  --cijena  DEVIGIRANA vjerojatnost te strane (0–1), ne kvota
  --skupina stupac koji označava testiranu skupinu (1/True); bez njega se gleda cijela datoteka

Ispis: 0 podaci (prazna polja, sumnjive vrijednosti) · 1 skupina (edge, interval po klasteru, polovice,
ROI) · 2 snaga · 3 isti pojas cijene · 4 permutacija po pojasu · 5 monotonost. Ništa ne piše na disk.
"""
import argparse
import math
import os
import sys
from statistics import NormalDist

import numpy as np
import pandas as pd

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
Z = NormalDist()
K80 = Z.inv_cdf(0.95) + Z.inv_cdf(0.80)          # 80% snage, jednostrano 5% (kao snaga.py)


def ucitaj(put):
    ext = os.path.splitext(put)[1].lower()
    if ext in (".pkl", ".pickle"):
        return pd.read_pickle(put)
    if ext == ".csv":
        return pd.read_csv(put)
    if ext == ".parquet":
        return pd.read_parquet(put)
    raise SystemExit(f"Nepoznat format: {ext} (pkl, csv, parquet)")


def boot(vals, klaster, reps=2000, seed=14):
    """Bootstrap po klasteru (npr. turnir): vraća raspodjelu prosjeka po retku."""
    g = pd.Series(vals).groupby(np.asarray(klaster))
    s, n = g.sum().to_numpy(), g.size().to_numpy()
    r = np.random.default_rng(seed)
    out = np.empty(reps)
    korak = max(1, 2_000_000 // max(len(s), 1))
    i = 0
    while i < reps:
        b = min(korak, reps - i)
        k = r.integers(0, len(s), (b, len(s)))
        out[i:i + b] = s[k].sum(1) / n[k].sum(1)
        i += b
    return out


def pp(x):
    return f"{x * 100:+.2f}pp"


def skupina_ispis(S, lbl, a):
    e = (S["_won"] - S["_p"]).to_numpy()
    bs = boot(e, S["_kl"].to_numpy(), a.bootstrap)
    lo, hi = np.quantile(bs, [0.025, 0.975])
    t = f"  {lbl}: n={len(S)}, pobijedi {S['_won'].mean():.1%}, cijena kaže {S['_p'].mean():.1%} → edge {pp(e.mean())} " \
        f"[{pp(lo)}, {pp(hi)}] (klastera {S['_kl'].nunique()})"
    if "_dat" in S:
        o = S.sort_values("_dat")
        h = len(o) // 2
        eo = (o["_won"] - o["_p"]).to_numpy()
        if h:
            t += f" | polovice {pp(eo[:h].mean())} / {pp(eo[h:].mean())}"
    if "_odds" in S:
        m = S["_odds"] > 1
        if m.any():
            t += f" | ROI po kvoti {((S.loc[m, '_won'] * S.loc[m, '_odds']) - 1).mean() * 100:+.1f}% (n={int(m.sum())})"
    print(t)
    return e.mean()


def holm_bh(ps):
    ps = np.asarray(ps, float)
    m = len(ps)
    o = np.argsort(ps)
    holm = np.empty(m)
    run = 0.0
    for r, i in enumerate(o):
        run = max(run, min(1.0, (m - r) * ps[i]))
        holm[i] = run
    bh = np.empty(m)
    run = 1.0
    for r in range(m - 1, -1, -1):
        i = o[r]
        run = min(run, ps[i] * m / (r + 1))
        bh[i] = min(run, 1.0)
    return holm, bh


def main(argv=None):
    ap = argparse.ArgumentParser(description="Standardne provjere edgea naspram devigirane cijene")
    ap.add_argument("--datoteka")
    ap.add_argument("--ishod")
    ap.add_argument("--cijena")
    ap.add_argument("--skupina")
    ap.add_argument("--klaster")
    ap.add_argument("--datum")
    ap.add_argument("--kvota")
    ap.add_argument("--x")
    ap.add_argument("--filtar")
    ap.add_argument("--bootstrap", type=int, default=2000)
    ap.add_argument("--permutacija", type=int, default=2000)
    ap.add_argument("--p-vrijednosti")
    ap.add_argument("--samotest", action="store_true")
    a = ap.parse_args(argv)

    if a.samotest:
        return samotest()
    if a.p_vrijednosti:
        ps = [float(x) for x in a.p_vrijednosti.split(",")]
        holm, bh = holm_bh(ps)
        print(f"=== VIŠESTRUKO TESTIRANJE: {len(ps)} testova; slučajno se uz 5% očekuje {len(ps) * 0.05:.1f} lažnih ===")
        for p, h, b in zip(ps, holm, bh):
            print(f"  p={p:.4f}  Holm {h:.4f}{' ✓' if h < 0.05 else ''}  BH {b:.4f}{' ✓' if b < 0.05 else ''}")
        return 0
    if not (a.datoteka and a.ishod and a.cijena):
        ap.error("trebaju --datoteka, --ishod i --cijena (ili --p-vrijednosti / --samotest)")

    d = ucitaj(a.datoteka)
    if a.filtar:
        d = d.query(a.filtar)
    print(f"=== 0. PODACI: {len(d)} redaka ({os.path.basename(a.datoteka)}"
          f"{', filtar: ' + a.filtar if a.filtar else ''}) ===")
    stupci = [c for c in (a.ishod, a.cijena, a.skupina, a.klaster, a.datum, a.kvota, a.x) if c]
    for c in stupci:
        if c not in d.columns:
            raise SystemExit(f"Stupac '{c}' ne postoji. Postoje: {', '.join(map(str, d.columns[:40]))}")
        s = d[c]
        prazno = s.isna().mean()
        dod = ""
        if pd.api.types.is_numeric_dtype(s):
            vc = s.value_counts(normalize=True)
            if len(vc) and vc.iloc[0] > 0.2 and c not in (a.ishod, a.skupina):
                dod = f"; NAJČEŠĆA vrijednost {vc.index[0]} u {vc.iloc[0]:.0%} redaka — zadana vrijednost?"
            for zad in (1500, 0):
                if c not in (a.ishod, a.skupina) and (s == zad).mean() > 0.05:
                    dod += f"; vrijednost {zad} u {(s == zad).mean():.0%} redaka (tihi null?)"
        print(f"  {c}: prazno {prazno:.1%}{dod}")
    d = d.dropna(subset=[a.ishod, a.cijena]).copy()
    d["_won"] = d[a.ishod].astype(float)
    d["_p"] = d[a.cijena].astype(float).clip(1e-6, 1 - 1e-6)
    if not set(np.unique(d["_won"])) <= {0.0, 1.0}:
        raise SystemExit("--ishod mora biti 0/1")
    if (d[a.cijena] > 1).any():
        raise SystemExit("--cijena mora biti vjerojatnost 0–1 (devigirana), ne kvota")
    d["_kl"] = d[a.klaster].astype(str) if a.klaster else np.arange(len(d)).astype(str)
    if a.datum:
        d["_dat"] = pd.to_datetime(d[a.datum])
    if a.kvota:
        d["_odds"] = pd.to_numeric(d[a.kvota], errors="coerce")
    grp = d[a.skupina].fillna(0).astype(bool) if a.skupina else pd.Series(True, index=d.index)
    G, R = d[grp], d[~grp]
    cal = (d["_won"] - d["_p"]).mean()
    print(f"  kalibracija cijele datoteke: pobjede {d['_won'].mean():.1%}, cijena {d['_p'].mean():.1%} "
          f"({pp(cal)}) — veliko odstupanje znači krivo poravnanje strana ili kvota")

    print("\n=== 1. SKUPINA ===")
    if len(G) == 0:
        raise SystemExit("skupina je prazna")
    obs = skupina_ispis(G, "skupina", a)
    if len(R):
        skupina_ispis(R, "ostali", a)

    print("\n=== 2. SNAGA ===")
    sd = math.sqrt(float((G["_p"] * (1 - G["_p"])).mean()))
    se = sd / math.sqrt(len(G))
    zv = obs / se
    print(f"  n={len(G)}: 95% interval ±{196 * se:.1f}pp; najmanji edge vidljiv uz 80% snage {100 * K80 * se:.1f}pp; "
          f"z={zv:+.2f}, šum daje ovako velik edge (obostrano) u {2 * (1 - Z.cdf(abs(zv))):.1%} slučajeva")
    print(f"  odbaciti ('nema ničega') smije se tek uz interval ±4pp ili uži → treba n ≈ "
          f"{math.ceil((1.96 * sd / 0.04) ** 2)}")

    if len(R):
        print("\n=== 3. ISTI POJAS CIJENE (širina 0,05): skupina − ostali ===")
        band = np.minimum((d["_p"] / 0.05).astype(int), 19)
        num = den = 0.0
        for b in sorted(band.unique()):
            x, y = d[grp & (band == b)], d[~grp & (band == b)]
            if len(x) and len(y):
                ex, ey = (x["_won"] - x["_p"]).mean(), (y["_won"] - y["_p"]).mean()
                num += len(x) * (ex - ey)
                den += len(x)
                if len(x) >= 5:
                    print(f"  {b * 0.05:.2f}–{b * 0.05 + 0.05:.2f}: skupina n={len(x)} {pp(ex)} | ostali n={len(y)} "
                          f"{pp(ey)} | razlika {pp(ex - ey)}")
        if den:
            print(f"  ponderirana razlika unutar pojasa: {pp(num / den)} (pokriva {int(den)} od {len(G)} iz skupine)")

        print(f"\n=== 4. PERMUTACIJA: isti broj mečeva po pojasu cijene (0,025) iz SVIH, {a.permutacija}× ===")
        bf = np.minimum((d["_p"] / 0.025).astype(int), 39).to_numpy()
        e_all = (d["_won"] - d["_p"]).to_numpy()
        g_arr = grp.to_numpy()
        need = {b: int((g_arr & (bf == b)).sum()) for b in np.unique(bf)}
        pool = {b: np.flatnonzero(bf == b) for b in need if need[b]}
        r = np.random.default_rng(2026)
        null = np.empty(a.permutacija)
        for i in range(a.permutacija):
            pick = np.concatenate([r.choice(pool[b], need[b], replace=False) for b in pool])
            null[i] = e_all[pick].mean()
        print(f"  nasumičan izbor: prosjek {pp(null.mean())}, 95% raspon [{pp(np.quantile(null, .025))}, "
              f"{pp(np.quantile(null, .975))}]; opaženo {pp(obs)}")
        print(f"  udio izvlačenja ≥ opaženog {np.mean(null >= obs):.1%} | ≤ opaženog {np.mean(null <= obs):.1%} "
              f"(ispod 5% u smjeru tvrdnje = nije samo pojas cijene)")

    if a.x:
        print(f"\n=== 5. MONOTONOST: edge po petinama '{a.x}' (skupina) ===")
        xs = pd.to_numeric(G[a.x], errors="coerce")
        q = pd.qcut(xs, 5, labels=False, duplicates="drop")
        eds = []
        for k in sorted(q.dropna().unique()):
            m = q == k
            e = (G.loc[m, "_won"] - G.loc[m, "_p"]).mean()
            eds.append(e)
            print(f"  petina {int(k) + 1}: {a.x} {xs[m].min():.3g}–{xs[m].max():.3g}, n={int(m.sum())}, edge {pp(e)}")
        dif = np.diff(eds)
        oblik = "raste" if (dif > 0).all() else "pada" if (dif < 0).all() else "NEMONOTONO"
        print(f"  oblik: {oblik} (nemonotono i ponovljeno = nema mehanizma)")
    return 0


def samotest():
    """Alat na umjetnim podacima: ispis mora biti TOČNO jednak izravnom izračunu; bez učinka ~0 i permutacija
    bez signala; uz +5pp mora ga vidjeti. (Prva inačica s n=12.000 pala je jer je jedno izvlačenje slučajno
    dalo +2,2pp umjesto +5 — alat je bio točan, test prestrog; zato veći n i provjera točnosti.)"""
    r = np.random.default_rng(7)
    n = 40000
    p = r.uniform(0.2, 0.85, n)
    tid = r.integers(0, 600, n)
    nula = r.random(n) < 0.1
    s5 = r.random(n) < 0.1
    won = (r.random(n) < np.where(s5, np.minimum(p + 0.05, 0.99), p)).astype(int)
    izravno = {"nula": (won[nula] - p[nula]).mean() * 100, "s5": (won[s5] - p[s5]).mean() * 100}
    df = pd.DataFrame({"won": won, "p": p, "tid": tid, "nula": nula, "s5": s5,
                       "date": pd.Timestamp("2025-01-01") + pd.to_timedelta(np.arange(n) // 20, unit="D")})
    put = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_samotest.pkl")
    df.to_pickle(put)
    try:
        import contextlib
        import io
        ok = True
        for col, ocek in (("nula", "0"), ("s5", "+5")):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                main(["--datoteka", put, "--ishod", "won", "--cijena", "p", "--skupina", col, "--klaster", "tid",
                      "--datum", "date", "--permutacija", "500", "--bootstrap", "500"])
            txt = buf.getvalue()
            red = [l for l in txt.splitlines() if l.strip().startswith("skupina:")][0]
            e = float(red.split("edge ")[1].split("pp")[0])
            perm = [l for l in txt.splitlines() if "udio izvlačenja" in l][0]
            ge = float(perm.split("≥ opaženog ")[1].split("%")[0])
            tocno = abs(e - izravno[col]) < 0.006
            if ocek == "0":
                good = tocno and abs(e) < 2.0 and 2.0 < ge < 98.0
            else:
                good = tocno and 3.0 < e < 7.0 and ge < 1.0
            ok &= good
            print(f"  {'OK ' if good else 'PALO'} skupina '{col}' (pravi učinak {ocek}pp): edge {e:+.2f}pp "
                  f"(izravno {izravno[col]:+.2f}pp), permutacija ≥ {ge:.1f}%")
        holm, bh = holm_bh([0.01, 0.04, 0.03, 0.20])
        good = np.allclose(holm, [0.04, 0.09, 0.09, 0.20]) and np.allclose(bh, [0.04, 0.0533333, 0.0533333, 0.20])
        ok &= good
        print(f"  {'OK ' if good else 'PALO'} Holm {np.round(holm, 4).tolist()}  BH {np.round(bh, 4).tolist()}")
        print("SAMOTEST PROŠAO" if ok else "SAMOTEST PAO")
        return 0 if ok else 1
    finally:
        os.remove(put)


if __name__ == "__main__":
    sys.exit(main())
