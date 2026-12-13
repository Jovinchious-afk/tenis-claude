# -*- coding: utf-8 -*-
"""Zimska revizija 13.12.2026 — popis svih riješenih analiza od 09.11.2026 (13.12.2026 19:28). SAMO ČITA base.pkl."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from r_base import DUMP  # noqa: E402

d = pd.read_pickle(os.path.join(DUMP, "base.pkl"))
d = d[d.nos_period].sort_values(["date", "created"])
print("datum | turnir | runda | pick (kvota, model %) – protivnik | ishod | cijena | Nose | nos-odluka (tiket %) | na tiketu")
for r in d.itertuples(index=False):
    nt = r.no_na_tiketu or ""
    print(f"{str(r.date)[:10]} | {str(r.tournament)[:18]} | {r.round} | {r.pick} ({r.odds:.2f}, {r.conf:.0f}) – {r.opp} | "
          f"{'✓' if r.win == 1 else '✗'} | {100 * r.p_dev:.0f}% | {r.nose_suit or '-'} | {r.no_odluka or '-'} "
          f"({r.no_conf_tiket if r.no_conf_tiket == r.no_conf_tiket else '-'}) | {nt}")
