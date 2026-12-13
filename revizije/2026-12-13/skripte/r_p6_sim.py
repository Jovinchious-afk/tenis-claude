# -*- coding: utf-8 -*-
"""P6 — simulacija hodom naprijed: bodovanje tiketa S value bonusom i BEZ njega (13.12.2026 20:54).

Koristi provjerenu simulaciju revizije 08.11.2026 (`revizije/2026-11-08/skripte/r_bodovanje_sim.py`) bez
izmjene, samo na dumpu od 13.12.2026 i do 22.11.2026 (Stockholm i ATP Finals uključeni). Nos kako je SADA u
kodu (uključujući P2 i isključenje ekipnih natjecanja). Težine nosa svaki dan samo iz dana PRIJE.
Prag (DESIGN_DOC P6): bez bonusa edge nogu i ROI jednaki ili bolji -> bonus van.
    python revizije/2026-12-13/skripte/r_p6_sim.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
OLD = os.path.join(ROOT, "revizije", "2026-11-08", "skripte")
sys.path.insert(0, ROOT)
sys.path.insert(0, OLD)
import r_bodovanje_sim as rbs  # noqa: E402

rbs.OD, rbs.DO = "2026-09-27", "2026-11-22"
rbs.TJEDNI = [("Azija", "2026-09-27", "2026-10-18"), ("Lyon/Bruxelles/Almaty", "2026-10-19", "2026-10-25"),
              ("Basel/Beč", "2026-10-26", "2026-11-01"), ("Pariz", "2026-11-02", "2026-11-08"),
              ("Stockholm + Finals", "2026-11-09", "2026-11-22")]
DUMP = os.path.join(ROOT, ".cache", "rev_2026-12-13", "analyzed_matches.json")

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    rows = json.load(open(DUMP, encoding="utf-8"))
    for r in rows:
        cs = r.get("context_snapshot")
        if isinstance(cs, dict):
            cs["_datum"] = str(r.get("match_date"))[:10]
    by_date = {}
    for r in rows:
        if r.get("predicted_winner") and r.get("predicted_confidence"):
            by_date.setdefault(str(r.get("match_date"))[:10], []).append(r)
    print(f"Simulacija {rbs.OD} – {rbs.DO}, ulog 50; tjedni edge: Azija | Lyon.. | Basel/Beč | Pariz | Stockholm+Finals")
    for oz, opis, fn in (("B-a", "sadašnje bodovanje (S value bonusom)", None),
                         ("B-b", "BEZ value bonusa", rbs.napravi_bodovanje(value=False))):
        rbs.tb._score_combo = fn or rbs.ORIG_SCORE
        rbs.postavi_znak()
        rbs.sazetak(oz, opis, *rbs.simuliraj(rows, by_date))
    rbs.tb._score_combo = rbs.ORIG_SCORE


def p2_usporedba():
    """Dodatak (isti dan): ista simulacija S pravilom P2 (sadašnji kod) i BEZ njega (staro ponašanje)."""
    rows = json.load(open(DUMP, encoding="utf-8"))
    for r in rows:
        cs = r.get("context_snapshot")
        if isinstance(cs, dict):
            cs["_datum"] = str(r.get("match_date"))[:10]
    by_date = {}
    for r in rows:
        if r.get("predicted_winner") and r.get("predicted_confidence"):
            by_date.setdefault(str(r.get("match_date"))[:10], []).append(r)
    rbs.tb._score_combo = rbs.ORIG_SCORE
    rbs.postavi_znak()
    orig = rbs.no.smije_autsajder
    rbs.sazetak("P2+", "S pravilom P2 (nema autsajdera protiv POTVRDI)", *rbs.simuliraj(rows, by_date))
    rbs.no.smije_autsajder = lambda s: (True, "")
    try:
        rbs.sazetak("P2-", "BEZ pravila P2 (staro ponašanje)", *rbs.simuliraj(rows, by_date))
    finally:
        rbs.no.smije_autsajder = orig


if __name__ == "__main__" and "--p2" in sys.argv:
    p2_usporedba()
