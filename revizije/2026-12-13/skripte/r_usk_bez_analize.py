# -*- coding: utf-8 -*-
"""T9 dodatak: noge tiketa bez pripadajuće analize — po mjesecu (13.12.2026 19:04). SAMO ČITA dump."""
import os, sys
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib.util
spec = importlib.util.spec_from_file_location("u", os.path.join(os.path.dirname(os.path.abspath(__file__)), "r_uskladenost.py"))
import io, contextlib
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    u = importlib.util.module_from_spec(spec); spec.loader.exec_module(u)
miss = [r for r in u.rows if r["am_pick"] is None]
print("bez analize po mjesecu:", sorted(Counter(str(r["match_date"])[:7] for r in miss).items()))
print("po statusu:", Counter(r["status"] for r in miss))
amd = sorted(str(r["match_date"])[:10] for r in u.am)
print("analyzed_matches od", amd[0], "do", amd[-1])
late = [r for r in miss if str(r["match_date"]) >= "2026-08-01"]
print("od 01.08. bez analize:", len(late))
for r in late[:20]:
    print(" ", r["match_date"], r["status"], r["p1"], "-", r["p2"], "| pick", r["leg_pick"])
