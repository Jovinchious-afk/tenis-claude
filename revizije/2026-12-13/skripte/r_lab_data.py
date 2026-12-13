# -*- coding: utf-8 -*-
"""Zimska revizija 13.12.2026 — povijesni laboratorij na NOVIM podacima (13.12.2026 19:09).

Isti kod kao `revizije/2026-09-27/skripte/lab_data.py` (uvozi se, ništa se u njemu ne mijenja), samo
s drugim mapama: novi Excel 2026 (korisnik, Downloads 13.12.2026 18:12; 2.601 meč do ATP Finala) i
svježi TML 2025–2026 (preuzet 13.12.2026). Stare mape `.cache/tennis-data`, `.cache/tml` i `.cache/lab`
se NE diraju. Izlaz: `.cache/lab_2026-12-13/{td_joined,tml}.pkl`.
    python revizije/2026-12-13/skripte/r_lab_data.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "revizije", "2026-09-27", "skripte"))
import lab_data as L  # noqa: E402

LAB = os.path.join(ROOT, ".cache", "lab_2026-12-13")
L.TD_DIR = os.path.join(LAB, "tennis-data")
L.TML_DIR = os.path.join(LAB, "tml")
L.LAB_CACHE = LAB

if __name__ == "__main__":
    td = L.load_td()
    tml = L.load_tml()
    td = L.join_td_tml(td, tml)
    n, ok = len(td), td["tml_idx"].notna().sum()
    print(f"tennis-data s poštenom cijenom: {n} | izvor: {td['fair_src'].value_counts().to_dict()}")
    print(f"spojeno s TML: {ok} ({100 * ok / n:.1f}%) | od 07.10.2026: {int((td.Date >= '2026-10-07').sum())} "
          f"(spojeno {int(td[td.Date >= '2026-10-07'].tml_idx.notna().sum())})")
    td.to_pickle(os.path.join(LAB, "td_joined.pkl"))
    tml.to_pickle(os.path.join(LAB, "tml.pkl"))
